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
