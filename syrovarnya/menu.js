const search = document.querySelector('input')
const sections = [...document.querySelectorAll('section')]
const dialog = document.querySelector('dialog')
const nav = document.querySelector('nav')
const empty = document.querySelector('#empty')
const normalize = text => text.toLowerCase().replaceAll('ё', 'е').replace(/[^а-яa-z0-9]+/g,' ').trim()
// Match common Russian case endings, while preserving short terms and numbers.
const stem = word => word.replace(/^([а-я]{4,}?)(ами|ями|ыми|ими|ой|ая|ый|ий|ое|ую|ые|ых|ого|ому|ом|ов|ам|я|а|у|е|и|ы|ю)$/,'$1')
const searchable = node => [...node.querySelectorAll('span,b,h2,h3,p')].map(el =>
  [...el.childNodes].map(child=>child.textContent).join(' ')).join(' ')
const entries = sections.map(section => {
  const title = section.querySelector('h2').textContent
  const rows = [...section.querySelectorAll('.dish')].map(row => {
    const pair = row.nextElementSibling?.classList.contains('pair') ? row.nextElementSibling : null
    const text = [title,searchable(row),pair && searchable(pair)].join(' ')
    return {row,pair,text:normalize(text)}
  })
  return {section,rows,combo:section.id==='s2'?normalize(searchable(section)):''}
})
function filterMenu() {
  const words = normalize(search.value).split(' ').filter(Boolean)
  const matches = text => words.every(word => text.includes(word) ||
    (word.length>4 && text.split(' ').some(token=>stem(token)===stem(word))))
  for (const {section,rows,combo} of entries) {
    if (combo) {
      section.hidden = !matches(combo)
      continue
    }
    for (const {row,pair,text} of rows) {
      row.hidden = !matches(text)
      if (pair) pair.hidden = row.hidden
    }
    section.hidden = rows.every(({row}) => row.hidden)
  }
  empty.hidden = sections.some(section => !section.hidden)
}
search.addEventListener('input', () => {
  filterMenu()
  scrollTo(0,document.querySelector("header").offsetHeight)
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
    progress()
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
  setTimeout(dismiss,4600)
}
