(() => {
  const get = id => document.getElementById(id)
  const frame = get('simulator'), grasp = get('grasp'), player = get('openPlayer')
  const src = new URL('./sim/player.html', location.href)
  const allowed = new Set(['hand', 'assist', 'video', 'view', 't', 'assets', 'trial'])
  function options(url) {
    const query = new URLSearchParams()
    for (const [key, value] of url.searchParams) {
      if (allowed.has(key)) query.set(key, value)
    }
    return query
  }
  const expand = get('expand')
  expand.onclick = () => {
    const full = get('robotLab').classList.toggle('expanded')
    expand.textContent = full ? 'Restore' : 'Expand'
    expand.setAttribute('aria-pressed', full)
  }
  function escape(event) {
    if (event.key === 'Escape' && get('robotLab').classList.contains('expanded')) expand.click()
  }
  document.addEventListener('keydown', escape)
  frame.onload = () => {
    const doc = frame.contentDocument
    if (!doc) return
    doc.addEventListener('keydown', escape)
    const style = doc.createElement('link')
    style.rel = 'stylesheet'
    style.href = new URL('./player.css?v=kitchen1', location.href)
    doc.head.append(style)
  }
  grasp.onchange = () => {
    const inner = frame.contentDocument?.getElementById('physics')
    if (!inner) return
    inner.value = grasp.value
    inner.dispatchEvent(new Event('change'))
  }
  window.addEventListener('message', event => {
    if (event.origin !== location.origin || event.source !== frame.contentWindow ||
        event.data?.type !== 'hot3d-player') return
    const url = new URL(event.data.url, location.href)
    if (url.origin !== src.origin || url.pathname !== src.pathname) return
    const query = options(url)
    player.href = url.href
    grasp.value = ({on:'assist', reference:'reference'})[query.get('assist')] || 'raw'
    grasp.disabled = false
    history.replaceState(null, '', '?' + query)
  })
  const query = options(new URL(location.href))
  history.replaceState(null, '', location.pathname + (query.size ? '?' + query : ''))
  src.search = query
  grasp.disabled = true
  player.href = frame.src = src.href
})()
