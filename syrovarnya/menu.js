const search = document.querySelector('input')
const sections = [...document.querySelectorAll('section')]
const dialog = document.querySelector('dialog')
const nav = document.querySelector('nav')
const empty = document.querySelector('#empty')
const normalize = text => text.toLowerCase().replaceAll('ё', 'е')
function filterMenu() {
  const words = normalize(search.value).trim().split(/\s+/)
  const matches = text => words.every(word => normalize(text).includes(word))
  for (const section of sections) {
    const title = section.querySelector('h2').textContent
    const rows = [...section.querySelectorAll('.dish')]
    const combo = section.id === 's2'
    for (const row of rows) {
      row.hidden = !combo && !matches(title + ' ' + row.textContent)
      const extra = row.nextElementSibling
      if (extra?.classList.contains('pair')) {
        if (matches(extra.textContent)) row.hidden = false
        extra.hidden = row.hidden
      }
    }
    section.hidden = combo ? !matches(section.textContent) : rows.every(row => row.hidden)
  }
  empty.hidden = sections.some(section => !section.hidden)
}
search.addEventListener('input', () => {
  filterMenu()
  nav.scrollIntoView()
})
document.querySelector('#open').onclick = () => {
  dialog.showModal()
  dialog.scrollTop = 0
}
dialog.querySelector('button').onclick = () => dialog.close()
dialog.addEventListener('click', event => {
  const link = event.target.closest('a')
  if (!link) return
  search.value = ''
  filterMenu()
  dialog.close()
})
const strip = nav.querySelector('.tabs')
const tabs = [...strip.children]
const find = nav.querySelector('#find')
const field = nav.querySelector('label')
function searching(on) {
  strip.hidden = on
  field.hidden = !on
  find.setAttribute('aria-expanded',String(on))
  if (on) search.focus()
  else {
    search.value = ''
    filterMenu()
    highlight()
  }
}
find.onclick = () => searching(field.hidden)
document.querySelector('#cancel').onclick = () => searching(false)
search.onkeydown = event => {
  if (event.key === 'Escape') searching(false)
}
dialog.querySelectorAll('a').forEach(a => a.onclick = () => searching(false))
function highlight() {
  if (strip.hidden) return
  const i = innerHeight + scrollY >= document.documentElement.scrollHeight - 1
    ? tabs.length - 1 : Math.max(0,sections.findLastIndex(s => s.getBoundingClientRect().top <= 90))
  if (tabs[i].hasAttribute('aria-current')) return
  tabs.forEach(a => a.removeAttribute('aria-current'))
  const a = tabs[i]
  a.setAttribute('aria-current','location')
  strip.scrollBy({left:a.getBoundingClientRect().left - strip.getBoundingClientRect().left - 12,
    behavior:document.documentElement.classList.contains('moving') ? 'smooth' : 'auto'})
}
addEventListener('scroll',highlight,{passive:true})
highlight()

if ('IntersectionObserver' in window) {
  const chapters = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue
      entry.target.classList.add('entered')
      chapters.unobserve(entry.target)
    }
  }, {rootMargin:'0px 0px -48px'})
  sections.forEach(section => chapters.observe(section))
}

const motionButton = document.querySelector('#motion')
const reduced = matchMedia('(prefers-reduced-motion: reduce)')
const motionKey = 'syrovarnya-motion'
let preference = new URLSearchParams(location.search).get('motion')
if (!['on','off'].includes(preference)) {
  preference = null
  try { preference = localStorage.getItem(motionKey) } catch {}
}
function applyMotion() {
  const enabled = preference ? preference === 'on' : !reduced.matches
  document.documentElement.classList.toggle('moving', enabled)
  motionButton.setAttribute('aria-pressed',String(enabled))
  motionButton.title = enabled ? 'Отключить анимацию' : 'Включить анимацию'
  motionButton.hidden = false
}
motionButton.onclick = () => {
  preference = document.documentElement.classList.contains('moving') ? 'off' : 'on'
  try { localStorage.setItem(motionKey,preference) } catch {}
  const url = new URL(location.href)
  if (url.searchParams.has('motion')) {
    url.searchParams.delete('motion')
    history.replaceState(history.state,'',url)
  }
  applyMotion()
}
reduced.addEventListener?.('change',applyMotion)
applyMotion()

dialog.querySelectorAll('a').forEach((a,i)=>a.style.setProperty('--lag',i*32+'ms'))
if ('IntersectionObserver' in window) {
  const dishes = new IntersectionObserver(entries => {
    let order = 0
    for (const {target,isIntersecting} of entries) {
      if (!isIntersecting) continue
      target.style.setProperty('--lag', Math.min(order++,6)*45+'ms')
      target.classList.add('arrived')
      dishes.unobserve(target)
    }
  })
  document.querySelectorAll('.dish,.pair').forEach(row=>dishes.observe(row))
}
function progress(){
  const length = document.documentElement.scrollHeight-innerHeight
  nav.style.setProperty('--progress', length>0 ? Math.min(1,Math.max(0,scrollY/length)) : 0)
}
addEventListener('scroll',progress,{passive:true})
addEventListener('resize',progress)
search.addEventListener('input',progress)
progress()

const intro = document.querySelector('#intro')
if (!location.hash && !scrollY && document.documentElement.classList.contains('moving')) {
  intro.hidden = false
  function dismiss() {
    intro.hidden = true
    removeEventListener('keydown', dismiss)
    removeEventListener('scroll', dismiss)
    reduced.removeEventListener?.('change', dismiss)
  }
  intro.onclick = dismiss
  intro.onanimationend = event => {
    if (event.target === intro) dismiss()
  }
  addEventListener('keydown', dismiss)
  addEventListener('scroll', dismiss, {passive:true})
  reduced.addEventListener?.('change', dismiss)
  setTimeout(dismiss,2300)
}
