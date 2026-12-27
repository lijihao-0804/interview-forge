"""Real personal-library POSTs, browser, local chat and optional isolated AH fixture."""

from playwright.sync_api import expect

from tests.coach_materials_browser import main, voice

URL = "/api/chat/documents"
A = "消息重投采用业务编号去重。"
B = "负责消息重投的去重回归测试。"


def pick(page, modal, shot):
    box = page.locator("#projectLibrary")
    for n in (1, 2):
        box.get_by_label(f"搜索范围 · 合成记事{n}").check()
    box.get_by_label("查找关键词").fill("重投")
    box.get_by_text("查找片段", exact=True).click()
    expect(box.locator(".cd-hit")).to_have_count(2)
    assert "未授权本次检索" not in box.inner_text()
    shot("matches")
    for n in (0, 1):
        box.locator(".cd-hit").nth(n).get_by_text("加入本次资料", exact=True).click()


def run(page, out, width, info, stream, voices, shot):
    modal = page.locator("#materialsPanel")
    expect(modal).to_be_visible()
    base = page.url.split("/pages/")[0]
    scope = page.request.get(base + "/api/chat/materials").json()["scope"]

    def call(op, **data):
        response = page.request.post(
            base + URL,
            data={"scope": scope, "op": op, **data},
            headers={"Origin": base},
        )
        assert response.ok, (op, response.status)
        return response.json()

    def save(n, text, kind):
        title = f"合成记事{n}"
        library = page.locator("#projectLibrary")
        buffer = text.encode("utf8")
        if kind == "pdf":
            pdf_page = page.context.browser.new_page()
            pdf_page.set_content(
                "<p style='font:20px Microsoft YaHei'>" + text + "</p>"
            )
            buffer = pdf_page.pdf(format="A4")
            pdf_page.close()
        library.get_by_label("选择文档", exact=True).set_input_files(
            {
                "name": f"note.{kind}",
                "mimeType": "application/pdf" if kind == "pdf" else "text/plain",
                "buffer": buffer,
            }
        )
        expect(library.get_by_label("待保存文字")).to_have_value(text)
        library.get_by_label("文档标题").fill(title)
        submit = library.get_by_text("确认保存", exact=True)
        assert submit.is_disabled()
        library.get_by_label("同意保存文字", exact=True).check()
        submit.click()
        item = library.locator(".cd-item").filter(has_text=title)
        expect(item).to_contain_text("未授权")
        item.get_by_text("授权搜索", exact=True).click()
        library.get_by_label("同意授权搜索", exact=True).check()
        library.get_by_text("确认授权", exact=True).click()
        expect(item).to_contain_text("已授权")
        return next(
            r
            for r in page.request.get(base + URL).json()["documents"]
            if r["title"] == title
        )

    modal.locator("[data-tab=library]").click()
    a = save(1, A, "md")
    b = save(2, B, "txt")
    save(3, "未授权本次检索的词组。消息重投。", "pdf")
    expect(page.locator("#projectLibrary")).to_contain_text("合成记事1")
    pick(page, modal, shot)
    modal.locator("[data-tab=review]").click()
    boxes = modal.locator("article")
    expect(boxes).to_have_count(2)
    if B in boxes.first.locator("textarea").input_value():
        boxes.last.get_by_text("设为重点", exact=True).click()
    assert A in boxes.first.locator("textarea").input_value()
    boxes.first.locator("select").select_option("团队")
    boxes.last.locator("select").select_option("本人")
    approved = modal.locator(".pm-summary").inner_text()
    assert approved == "【S1】团队：" + A + "【S2】本人：" + B
    assert not stream and not voices
    modal.locator("#projectConsent").check()
    shot("two-sources")
    modal.get_by_text("请用文字追问", exact=True).click()
    expect(page.locator(".project-citation")).to_be_visible(timeout=18000)
    expect(page.locator("#send")).to_be_enabled()
    assert len(stream) == 1
    refs = stream[0]["project"]["document_refs"]
    assert [r["id"] for r in refs] == [a["id"], b["id"]]
    if info:
        expect(page.locator(".message.assistant .bubble").last).to_contain_text(
            "【S1】【S2】"
        )
    page.click(".project-citation")
    expect(modal).to_be_visible()
    expect(modal.get_by_text("这次发送的事实", exact=True)).to_be_visible()
    expect(modal).to_contain_text("合成记事2")
    if info:
        expect(modal.locator(".pm-cited")).to_have_count(2)
    shot("read-back")
    if info:
        modal.get_by_text("重新核对后再问", exact=True).click()
        modal.locator("#projectConsent").check()
        voice(page, out, width, approved)
        assert len(voices) == 3 and all(m["document_refs"] == refs for m in voices)
    else:
        call("revoke", id=b["id"], revision=b["revision"])
        expect(modal).not_to_be_visible(timeout=12000)
        assert not modal.text_content().count("合成记事")
        assert not page.locator(".project-citation").count()
        assert not page.locator(".pm-supplement").count()
    assert page.evaluate(
        "!JSON.stringify([sessionStorage,localStorage]).includes('合成记事')"
    )
    docs = page.request.get(base + URL).json()["documents"]
    for doc in docs:
        call("drop", id=doc["id"], revision=doc["revision"])
    assert not page.request.get(base + URL).json()["documents"]
    print(
        width,
        "evidence",
        len(refs),
        "text",
        len(stream),
        "voice",
        len(voices),
        "live documents after deletion",
        0,
        flush=True,
    )


if __name__ == "__main__":
    main(run, 1)
