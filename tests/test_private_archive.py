"""Real session cookies and zip fixtures exercise the private content boundary."""
from contextlib import ExitStack, closing
from datetime import timedelta, timezone
from pathlib import Path
import os
import sqlite3
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from fastapi.testclient import TestClient
from interview_forge.api.app import app
from interview_forge.api.routers import private_archive
from interview_forge.services import auth


class PrivateArchiveTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.archive = self.root / 'private.zip'
        with zipfile.ZipFile(self.archive, 'w') as z:
            for name, content in {'index.html':'<html><head></head><body><div class="archive-actions"></div>PRIVATE_FIXTURE</body></html>',
                                  'assets/app.js':'window.fixture = 1;', 'data/history-data.json':'{"private":true}',
                                  'assets/media/image.webp':'private-image'}.items():
                z.writestr('site/' + name, content)
        self.db = self.root / 'auth.db'
        with closing(self.connect()) as db, db:
            db.executescript('''CREATE TABLE users(id INTEGER,username TEXT,role TEXT,is_active INTEGER,ai_daily_limit INTEGER,nickname TEXT,lang TEXT,last_seen TEXT,email TEXT);
            CREATE TABLE sessions(token TEXT,user_id INTEGER,expires_at TEXT);''')
            for i,(name,role,active,expiry) in enumerate([
                ('owner','admin',1,'2099-01-01'),('admin','admin',1,'2099-01-01'),
                ('reader','user',1,'2099-01-01'),('inactive','admin',0,'2099-01-01'),
                ('expired','admin',1,'2000-01-01')],1):
                db.execute('INSERT INTO users VALUES(?,?,?,?,?,?,?,?,?)',(i,name,role,active,50,name,'java','',None))
                db.execute('INSERT INTO sessions VALUES(?,?,?)',(auth._session_digest(name+'-token'),i,expiry))
        runtime=SimpleNamespace(AUTH_DB_PATH=self.db,now_iso=lambda:'2026-11-15T00:00:00',
                                _maybe_purge_sessions=lambda:None,SESSION_TTL=timedelta(days=30),time=time,BUSINESS_TZ=timezone.utc)
        self.stack.enter_context(patch.object(auth,'connect_auth',side_effect=self.connect))
        self.stack.enter_context(patch.object(auth,'server_runtime',runtime))
        self.stack.enter_context(patch('interview_forge.runtime.shared.enabled',return_value=False))
        self.stack.enter_context(patch.object(private_archive,'server_runtime',SimpleNamespace(PERMANENT_ADMIN_USERNAME='owner')))
        self.stack.enter_context(patch.dict('os.environ',{'INTERVIEW_FORGE_PRIVATE_ARCHIVE':str(self.archive), 'INTERVIEW_FORGE_PRIVATE_ARCHIVE_DIR':''}))
        self.report = self.root / 'report'
        self.stack.enter_context(patch.object(private_archive, 'AGENTHUB_DIR', self.root / 'project-agenthub'))
        self.stack.enter_context(patch.object(private_archive, 'AGENTHUB_STUDY_DIR', self.root / 'agenthub-study'))
        self.stack.enter_context(patch.object(private_archive, 'VOLTEDU_DIR', self.root / 'voltedu'))
        self.stack.enter_context(patch.object(private_archive, 'REPORT_DIR', self.report))
        # The background chat reconciler must not open a second connection
        # against this intentionally minimal, temporary authentication schema.
        self.stack.enter_context(patch('interview_forge.api.app.run_recovery', return_value=None))
        self.qa = self.root / 'qa-study'
        self.stack.enter_context(patch.dict('os.environ', {'INTERVIEW_FORGE_INTERVIEW_QA_DIR': str(self.qa)}))
        self.client = self.stack.enter_context(TestClient(app))

    def connect(self):
        db=sqlite3.connect(self.db);db.row_factory=sqlite3.Row;return db

    def request(self,path,token=None,method='GET'):
        self.client.cookies.clear()
        return self.client.request(method,path,headers={'Cookie':'forge_session='+token} if token else {})

    def test_interview_directory_requires_permanent_admin(self):
        self.qa.mkdir()
        (self.qa / 'index.html').write_text('<html><body>QA_PRIVATE_INDEX</body></html>', encoding='utf8')
        url = '/library/interview-qa-study/index.html'
        for token, status in [(None, 401), ('reader-token', 403), ('admin-token', 403), ('owner-token', 200)]:
            response = self.request(url, token)
            self.assertEqual(response.status_code, status)
            self.assertEqual('QA_PRIVATE_INDEX' in response.text, status == 200)
            self.assertIn('no-store', response.headers['cache-control'])

    def test_every_resource_requires_permanent_admin_session(self):
        for path in ['/api/private-archive-status','/api/private-archive/index.html',
                     '/api/private-archive/assets/app.js','/api/private-archive/data/history-data.json',
                     '/api/private-archive/assets/media/image.webp']:
            for token,status in [(None,401),('forged',401),('reader-token',403),('admin-token',403),
                                 ('inactive-token',401),('expired-token',401),('owner-token',200)]:
                for method in ['GET','HEAD'] if 'status' not in path else ['GET']:
                    with self.subTest(path=path,token=token,method=method):
                        response=self.request(path,token,method)
                        self.assertEqual(response.status_code,status)
                        self.assertIn('no-store',response.headers['cache-control'])
                        if status!=200:self.assertNotIn('PRIVATE_FIXTURE',response.text)

    def test_shelf_metadata_requires_authorization_and_availability(self):
        for token in (None, 'reader-token', 'admin-token'):
            response = self.request('/api/private-archive-status', token)
            self.assertNotIn('entry', response.json())
            self.assertNotIn('AgentHub', response.text)
        response = self.request('/api/private-archive-status', 'owner-token')
        self.assertEqual(response.json()['entry']['url'], '/api/private-archive/index.html')
        self.assertEqual(response.headers['vary'], 'Cookie')
        with patch.object(private_archive, '_read_member', side_effect=FileNotFoundError):
            self.assertEqual(self.request('/api/private-archive-status', 'owner-token').json(),
                             {'available': False, 'url': '/api/private-archive/index.html'})

    def test_report_uses_same_roles_for_every_member(self):
        for path in ('index.html', 'assets/reader.css', 'chapters/review.html'):
            target = self.report / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text('REPORT_FIXTURE', encoding='utf-8')
            for method in ('GET', 'HEAD'):
                for token, status in ((None, 401), ('reader-token', 403), ('admin-token', 403), ('owner-token', 200)):
                    with self.subTest(path=path, method=method, token=token):
                        result = self.request('/library/development-history/'+path, token, method)
                        self.assertEqual(result.status_code, status)
                        self.assertIn('no-store', result.headers['cache-control'])
                        if status == 200 and method == 'GET':
                            self.assertIn('REPORT_FIXTURE', result.text)
                            self.assertEqual(result.headers['vary'], '*')
                        else:
                            self.assertNotIn('REPORT_FIXTURE', result.text)
        self.assertEqual(self.request('/library/development-history/extra.js', 'owner-token').status_code, 404)
        entries = self.request('/api/private-archive-status', 'owner-token').json()['entries']
        self.assertEqual([e['url'] for e in entries], ['/api/private-archive/index.html', private_archive.REPORT_URL])
        with patch.object(private_archive, '_read_member', side_effect=FileNotFoundError):
            self.assertEqual(self.request('/api/private-archive-status', 'owner-token').json()['entries'], entries[1:])

    def test_project_books_and_recent_history_take_precedence(self):
        books = ((private_archive.AGENTHUB_DIR, '/api/private-archive/',
                  ('index.html', 'data/recent-history.json', 'assets/hljs.js')),
                 (private_archive.VOLTEDU_DIR, '/library/voltedu-study/',
                  ('index.html', 'story/01-origin.html', 'media/cover.webp', 'assets/reader.css')),
                 (private_archive.AGENTHUB_STUDY_DIR, '/library/agenthub-study/',
                  ('index.html', 'chapter-01.html', 'chapter-37.html')))
        for directory, prefix, members in books:
            for member in members:
                target = directory / member
                target.parent.mkdir(exist_ok=True, parents=True)
                target.write_bytes(b'PROJECT_FIXTURE</body>')
                for method in ('GET', 'HEAD'):
                    for token, status in ((None, 401), ('reader-token', 403), ('admin-token', 403), ('owner-token', 200)):
                        with self.subTest(member=member, method=method, token=token):
                            result = self.request(prefix+member, token, method)
                            self.assertEqual(result.status_code, status)
                            self.assertIn('no-store', result.headers['cache-control'])
                            self.assertEqual(b'PROJECT_FIXTURE' in result.content, method == 'GET' and status == 200)
        urls = [entry['url'] for entry in self.request('/api/private-archive-status', 'owner-token').json()['entries']]
        self.assertEqual(urls, ['/api/private-archive/index.html', private_archive.VOLTEDU_URL, private_archive.AGENTHUB_STUDY_URL])

    def test_revocation_and_role_changes_apply_on_next_request(self):
        self.assertEqual(self.request('/api/private-archive/index.html','owner-token').status_code,200)
        with closing(self.connect()) as db, db:db.execute("UPDATE users SET role='user' WHERE username='owner'")
        self.assertEqual(self.request('/api/private-archive/index.html','owner-token').status_code,403)
        with closing(self.connect()) as db, db:db.execute("DELETE FROM sessions")
        self.assertEqual(self.request('/api/private-archive/data/history-data.json','owner-token').status_code,401)

    def test_reader_widgets_only_on_top_level_html(self):
        private_archive.AGENTHUB_DIR.mkdir()
        (private_archive.AGENTHUB_DIR / 'index.html').write_bytes(b'<html><body>reader</body></html>')
        urls = ['/api/private-archive/index.html']
        for directory, prefix, chapter in (
            (self.report, '/library/development-history/', 'chapters/origin.html'),
            (private_archive.VOLTEDU_DIR, '/library/voltedu-study/', 'story/origin.html'),
            (private_archive.AGENTHUB_STUDY_DIR, '/library/agenthub-study/', 'chapter-01.html'),
        ):
            for name in ('index.html', chapter):
                file = directory / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(b'<html><body>reader</body></html>')
                urls.append(prefix + name)
        for url in urls:
            with self.subTest(url=url):
                page = self.request(url, 'owner-token')
                for asset in ('ai-launcher.js', 'ai-page-context.js', 'feedback-widget.js', 'auth-widget.js'):
                    self.assertEqual(page.text.count(asset), 1)
                    self.assertNotIn(asset, self.request(url + '?embedded=1', 'owner-token').text)
                self.assertNotIn('feedback-widget.js', self.request(url, 'admin-token').text)

    def test_missing_configuration_and_public_repo_paths_fail_closed(self):
        for location in ['',str(private_archive.ROOT/'index.html'),'relative.zip']:
            with patch.dict('os.environ',{'INTERVIEW_FORGE_PRIVATE_ARCHIVE':location}):
                self.assertEqual(self.request('/api/private-archive/index.html','owner-token').status_code,503)
        with patch.object(private_archive,'server_runtime',SimpleNamespace(PERMANENT_ADMIN_USERNAME='')):
            self.assertEqual(self.request('/api/private-archive/index.html','owner-token').status_code,403)

    def test_traversal_unknown_files_and_conditional_requests(self):
        for path in ['data/%252e%252e/index.html','assets/../../private.zip','data/missing.json','assets/file.py','data//test.json']:
            response=self.request('/api/private-archive/'+path,'owner-token')
            self.assertNotEqual(response.status_code,200)
            self.assertNotIn('PRIVATE_FIXTURE',response.text)
        response=self.client.get('/api/private-archive/index.html',headers={'Cookie':'forge_session=owner-token','If-None-Match':'*'})
        self.assertEqual(response.status_code,200)
        self.assertNotIn('etag',response.headers)

    def test_only_html_integration_changes_archive_bytes(self):
        response=self.request('/api/private-archive/index.html','owner-token')
        self.assertIn('/assets/private-archive-theme.css',response.text)
        with zipfile.ZipFile(self.archive) as z:
            for name in ['assets/app.js','data/history-data.json','assets/media/image.webp']:
                self.assertEqual(self.request('/api/private-archive/'+name,'owner-token').content,z.read('site/'+name))
        self.assertEqual(self.request('/api/private-archive/index.html','owner-token','HEAD').content,b'')


    def test_no_unsafe_fallback_without_secure_directory_open(self):
        site = self.root / 'unsupported'
        site.mkdir()
        (site / 'index.html').write_text("DO_NOT_SERVE", encoding='utf8')
        with patch.dict(os.environ, {'INTERVIEW_FORGE_PRIVATE_ARCHIVE_DIR':str(site)}), \
                patch.object(os, 'supports_dir_fd', set()):
            response = self.request('/api/private-archive/index.html', 'owner-token')
            self.assertEqual(response.status_code, 503)
            self.assertNotIn('DO_NOT_SERVE', response.text)
            self.assertNotIn('PRIVATE_FIXTURE', response.text)


@unittest.skipUnless(os.open in os.supports_dir_fd and hasattr(os, "O_NOFOLLOW"),
                     "Extracted archive serving requires secure POSIX openat")
class PrivateDirectoryTests(PrivateArchiveTests):
    """Run the same real-session boundary suite against an extracted fixture."""
    def setUp(self):
        super().setUp()
        self.site = self.root / 'site'
        with zipfile.ZipFile(self.archive) as package:
            for info in package.infolist():
                target = self.site / info.filename.removeprefix('site/')
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(package.read(info))
        self.stack.enter_context(patch.dict('os.environ', {'INTERVIEW_FORGE_PRIVATE_ARCHIVE_DIR':str(self.site)}))

    def test_missing_configuration_and_public_repo_paths_fail_closed(self):
        for location in [str(self.root/'missing'), str(private_archive.ROOT), 'relative/site']:
            with patch.dict('os.environ', {'INTERVIEW_FORGE_PRIVATE_ARCHIVE_DIR':location}):
                self.assertIn(self.request('/api/private-archive/index.html','owner-token').status_code, (404,503))
                self.assertFalse(self.request('/api/private-archive-status','owner-token').json()['available'])
        with patch.object(private_archive,'server_runtime',SimpleNamespace(PERMANENT_ADMIN_USERNAME='')):
            self.assertEqual(self.request('/api/private-archive/index.html','owner-token').status_code,403)

    def test_directory_takes_priority_over_legacy_zip(self):
        (self.site/'assets/app.js').write_text('window.extracted = true;')
        self.assertEqual(self.request('/api/private-archive/assets/app.js','owner-token').text,'window.extracted = true;')

    def test_links_special_files_and_disallowed_members_are_never_served(self):
        target = self.site/'assets/app.js'
        target.unlink()
        outside = self.root/'outside.js';outside.write_text('PRIVATE_OUTSIDE')
        target.symlink_to(outside)
        self.assertNotEqual(self.request('/api/private-archive/assets/app.js','owner-token').status_code,200)
        target.unlink();os.link(outside,target)
        self.assertNotEqual(self.request('/api/private-archive/assets/app.js','owner-token').status_code,200)
        target.unlink();os.mkfifo(target)
        self.assertNotEqual(self.request('/api/private-archive/assets/app.js','owner-token').status_code,200)
        target.unlink()
        (self.site/'assets/extra.js').write_text('PRIVATE_OUTSIDE')
        self.assertEqual(self.request('/api/private-archive/assets/extra.js','owner-token').status_code,404)
        directory = self.site/'data'; directory.rename(self.root/'moved-data');directory.symlink_to(self.root/'moved-data',target_is_directory=True)
        self.assertNotEqual(self.request('/api/private-archive/data/history-data.json','owner-token').status_code,200)
        root_link=self.root/'linked-site';root_link.symlink_to(self.site,target_is_directory=True)
        with patch.dict('os.environ', {'INTERVIEW_FORGE_PRIVATE_ARCHIVE_DIR':str(root_link)}):
            self.assertNotEqual(self.request('/api/private-archive/index.html','owner-token').status_code,200)

    def test_oversized_regular_file_is_rejected(self):
        with (self.site/'assets/app.js').open('wb') as stream:
            stream.truncate(private_archive.MAX_MEMBER_BYTES+1)
        self.assertEqual(self.request('/api/private-archive/assets/app.js','owner-token').status_code,404)
