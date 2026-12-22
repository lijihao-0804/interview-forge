;(() => {
  function player(root, choices, build, draw) {
    root.innerHTML = `
      <div class="tl-controls">
        <select aria-label="演示情境，切换后从头开始"></select>
        <button type="button">上一步</button>
        <button type="button">下一步</button>
        <span class="tl-num"></span>
      </div>
      <div class="ag-stage"></div>
      <div class="tl-result ag-result" role="status" aria-atomic="true"></div>`
    const select = root.querySelector('select')
    const [prev, next] = root.querySelectorAll('button')
    const stage = root.querySelector('.ag-stage')
    for (const [value, name] of Object.entries(choices)) select.add(new Option(name, value))
    let steps, index
    function show(i) {
      index = i
      const step = steps[i]
      prev.disabled = i === 0
      next.disabled = i === steps.length - 1
      next.textContent = step.action || '下一步'
      root.querySelector('.tl-num').textContent = `${i + 1} / ${steps.length}`
      draw(stage, steps, i)
      root.querySelector('.ag-result').textContent = step.note
    }
    function start() {
      steps = build(select.value)
      show(0)
    }
    select.onchange = start
    prev.onclick = () => show(index - 1)
    next.onclick = () => show(index + 1)
    start()
  }

  window.TransformerLabs.register('workflow', root => {
    const names = ['搜索论文', '搜索 GitHub', '搜索行业报告', '论文分析', '代码分析', '行业分析', '综合比较', '生成报告']
    const deps = [[], [], [], [0], [1], [2], [3, 4, 5], [6]]
    const labels = { wait: '等待', ready: '就绪', run: '执行中', ok: '成功', fail: '失败', retry: '重试中' }

    function simulate(mode) {
      const frames = []
      const state = names.map(() => 'wait')
      let seconds = 0
      function save(note, action) {
        frames.push({ state: [...state], seconds, note, action })
      }
      function schedule(note) {
        const batch = names.map((_, i) => i).filter(i =>
          state[i] === 'wait' && deps[i].every(j => state[j] === 'ok'))
        batch.forEach(i => { state[i] = 'ready' })
        save(note, '启动任务')
        batch.forEach(i => { state[i] = 'run' })
        return batch
      }
      schedule('规划已完成。三项搜索互不依赖，可同时启动。')
      save('三项搜索同时开始。本例按批次调度，整批结束后再派发新任务。')
      seconds = 5
      state[0] = 'ok'
      save('论文已找到。论文分析的依赖已满足，等待本批结束。')
      seconds = 8
      state[1] = mode === 'timeout' ? 'fail' : 'ok'
      save(mode === 'timeout' ? 'GitHub 搜索超时，代码分析缺少输入。行业报告搜索继续。' : 'GitHub 搜索完成。行业报告搜索还需 2 秒。')
      seconds = 10
      state[2] = 'ok'
      if (state[1] === 'fail') {
        save('本批结束。保留两项成功结果，仅重试 GitHub 搜索。代码分析未完成前，综合比较无法启动。', '重试 GitHub')
        state[1] = 'retry'
        save('同一任务准备第 2 次尝试，依赖关系不变。', '开始重试')
        state[1] = 'run'
        save('假设重试仍耗时 8 秒，忽略退避时间。')
        seconds += 8
        state[1] = 'ok'
      }
      save('三项搜索均成功。调度器将检查各分析任务的依赖。', '检查依赖')
      for (const note of ['每项分析只读取对应的搜索结果，三项可并行。', '三份分析结果全部到齐，综合比较才就绪。', '综合比较已完成，生成报告所需的输入已备齐。']) {
        const batch = schedule(note)
        save(batch.map(i => names[i]).join('、') + '正在执行。', '完成本批')
        batch.forEach(i => { state[i] = 'ok' })
      }
      save('报告已生成。' + (seconds === 10 ? '三项搜索串行需 5 + 8 + 10 = 23 秒，理想并行只需 10 秒。' : '搜索阶段共 10 + 8 = 18 秒。已成功的两项搜索没有重复执行。'))
      return frames
    }

    function draw(stage, steps, i) {
      const { state, seconds } = steps[i]
      function node(j) {
        return `<div class="ag-node ag-${state[j]}">
          <div>${names[j]}</div><span>${labels[state[j]]}</span>
        </div>`
      }
      stage.innerHTML = `
        <div class="ag-caption">搜索阶段累计 <b class="tl-num">${seconds} 秒</b></div>
        <div class="ag-dag">
          ${[5, 8, 10].map((t, j) => `<div>
            <div class="tl-note">${t} 秒</div>${node(j)}
            <div class="ag-link ${state[j] === 'ok' ? 'ag-pass' : ''}">↓</div>
            ${node(j + 3)}
          </div>`).join('')}
          <div class="ag-join">↓</div>
          <div class="ag-tail">${node(6)}<div class="ag-link ${state[6] === 'ok' ? 'ag-pass' : ''}">↓</div>${node(7)}</div>
        </div>
        <div class="tl-note">箭头表示结果流向，汇合处须等齐三份结果。仅计算搜索耗时。</div>`
    }
    player(root, { normal: '全部成功', timeout: 'GitHub 首次超时' }, simulate, draw)
  })

  window.TransformerLabs.register('tools', root => {
    function exchange(mode) {
      const steps = []
      const roles = ['模型', '宿主', '工具服务']
      function send(from, to, label, data, note, error = false) {
        const route = from === to ? roles[from] : roles[from] + ' → ' + roles[to]
        steps.push({ from, to, label, data, note: route + ' · ' + note, error })
      }
      send(1, 2, '发现工具', 'tools/list · id = 1', '假设连接已建立。宿主通过 MCP Client 向 GitHub MCP Server 请求工具清单。')
      send(2, 1, '返回定义', 'id = 1 · list_issues(repo: string)', '服务端返回工具定义。本例简化参数，只要求仓库名 repo 为非空字符串。')
      send(1, 0, '提供工具', 'list_issues · 查询仓库 Issue', '宿主把工具定义转换成模型可用的函数描述，连同用户问题一起提供给模型。')
      let call = 'call_1'
      if (mode === 'invalid') {
        send(0, 1, '请求调用', 'call_1 · list_issues({"repo":42})', '模型生成了数字，和 repo 的字符串类型不符。工具尚未执行。')
        send(1, 0, '参数错误', 'call_1 · repo 应为字符串', '宿主校验失败，将错误回传模型重新生成参数。没有发送 tools/call。', true)
        call = 'call_2'
      }
      send(0, 1, '请求调用', `${call} · list_issues({"repo":"AgentHub"})`, '模型通过 Function Calling 选择函数并生成参数。宿主接下来检查参数和访问权限。')
      if (mode === 'denied') {
        send(1, 0, '权限拒绝', call + ' · 无仓库读取权限', '假设当前用户无权读取 AgentHub。宿主拒绝执行并回传原因，未发送 tools/call。', true)
        send(0, 0, '说明限制', '无法查询，请先申请仓库读取权限。', '模型说明访问限制，不能把权限拒绝解释成没有 Issue。')
      } else {
        send(1, 2, '调用工具', 'tools/call · id = 2 · list_issues · {"repo":"AgentHub"}', '参数和权限检查通过。宿主通过 MCP Client 发出请求，用 JSON-RPC id 匹配响应。')
        send(2, 1, '返回结果', 'id = 2 · #7 修复登录超时', '工具在服务端执行。宿主收到与 id = 2 对应的模拟结果。')
        send(1, 0, '回传模型', `call_id = ${call} · #7 修复登录超时`, '宿主将结果关联到模型的调用请求。call_id 和 MCP 的 JSON-RPC id 分属两层。')
        send(0, 0, '生成回答', '查到一条 Issue「#7 修复登录超时」。', '模型根据宿主回传的结果组织回答。')
      }
      return steps
    }

    function draw(stage, steps, i) {
      stage.innerHTML = `
        <div class="ag-caption">查询 AgentHub 的 Issue</div>
        <div class="ag-roles"><div>模型</div><div>宿主</div><div>工具服务</div></div>
        <div class="ag-protocol"><span>Function Calling</span><span>MCP</span></div>
        <div class="ag-seq">
          ${steps.map(({ from, to, label, error }, j) => {
            const dir = from === to ? 'end' : from < to ? 'right' : 'left'
            return `<div class="ag-row ${j === i ? 'ag-current' : j > i ? 'ag-future' : ''} ${error ? 'ag-error' : ''}">
              <div class="ag-msg ag-${dir} ${Math.max(from, to) === 2 ? 'ag-mcp' : ''}">
                <span>${label}</span>
              </div></div>`
          }).join('')}
        </div>
        <div class="ag-data">${steps[i].data}</div>
        <div class="tl-note">箭头指向接收方，底色标出当前步。消息为简写，全程离线模拟。</div>`
    }
    player(root, { normal: '成功回传', invalid: '参数错误后修正', denied: '权限拒绝' }, exchange, draw)
  })
})();
