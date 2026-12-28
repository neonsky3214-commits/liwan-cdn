;(() => {
const api='https://liwan-orders-production.up.railway.app/orders'
const params=new URLSearchParams(location.search)
const table=Number(params.get('table')),key=params.get('k')||''
const linked=Number.isInteger(table)&&table>=1&&table<=10&&/^[\w-]{16}$/.test(key)
const storage='liwan-order-v1-'+(linked?table:0)
const $=s=>document.querySelector(s)
const money=n=>n.toLocaleString('ru-RU')+' ₽'
const menu=new Map()
const rowMap=new Map()
const panel=$('#basket'),combo=$('#combo'),cart=$('#cart'),send=$('#send'),info=$('#order-info')
const title=linked?'Стол №'+table:'Мой заказ'
$('#table').textContent=title
let state={items:[],guests:1,note:'',allergies:'',id:crypto.randomUUID()},busy=false
function button(label,symbol,action){
 const el=document.createElement('button')
 el.type='button';el.setAttribute('aria-label',label);el.textContent=symbol;el.onclick=action
 return el
}
for(const row of document.querySelectorAll('[data-id]')){
 const {id,kind,price}=row.dataset
 const name=row.querySelector('span').cloneNode(true)
 name.querySelector('small')?.remove()
 const item={id,kind,price:Number(price),name:name.textContent.trim().replace(/^Идеально с /,'')}
 menu.set(id,item)
 if(!item.price)continue
 const add=button('Добавить '+item.name,'+',()=>kind==='combo'?combo.showModal():addItem(id,[]))
 add.className='plus'
 row.append(add);rowMap.set(id,add)
}
for(const select of combo.querySelectorAll('select')){
 for(const item of menu.values())if(item.kind===select.dataset.choice)select.add(new Option(item.name,item.id))
}
combo.querySelector('form').onsubmit=e=>{
 e.preventDefault()
 addItem(document.querySelector('[data-kind=combo]').dataset.id,[...combo.querySelectorAll('select')].map(s=>s.value))
 combo.close();e.target.reset()
}
try{
 const saved=JSON.parse(sessionStorage.getItem(storage))
 if(saved&&saved.items.every(i=>menu.has(i.product)&&i.choices.every(k=>menu.has(k))))state={...state,...saved}
}catch{}
function save(){
 try{sessionStorage.setItem(storage,JSON.stringify(state))}catch{}
}
function change(){
 state.id=crypto.randomUUID()
 info.textContent=''
 save();render()
}
function count(){return state.items.reduce((s,i)=>s+i.qty,0)}
function total(){return state.items.reduce((s,i)=>s+menu.get(i.product).price*i.qty,0)}
function addItem(product,choices){
 if(busy)return
 const found=state.items.find(i=>i.product===product&&i.choices.join()===choices.join())
 if(count()>=100||found?.qty>=30||(!found&&state.items.length>=35)){openCart();info.textContent='Достигнут лимит. Оформите следующий заказ отдельно.';return}
 if(found)found.qty++
 else state.items.push({product,choices,qty:1})
 change()
}
function step(n,label,fn,min,max){
 const group=document.createElement('div')
 group.className='step'
 const down=button('Уменьшить — '+label,'−',()=>fn(n-1)),up=button('Увеличить — '+label,'+',()=>fn(n+1))
 down.disabled=n<=min;up.disabled=n>=max
 group.append(down,String(n),up)
 return group
}
function render(){
 cart.hidden=!linked&&!count()
 $('#summary').textContent=count()?'Заказ · '+count():'Выберите блюда'
 $('#desk').textContent=linked?title:'В корзине'
 $('#cost').textContent=count()?money(total()):''
 cart.disabled=!count()
 for(const [id,b] of rowMap){
  const n=state.items.filter(i=>i.product===id).reduce((s,i)=>s+i.qty,0)
  b.textContent=n||'+';b.classList.toggle('filled',!!n)
  b.setAttribute('aria-label','Добавить '+menu.get(id).name+(n?', в заказе '+n:''))
 }
 $('#people').replaceChildren(step(state.guests,'Персоны',n=>{state.guests=n;change()},1,30))
 const list=$('#lines');list.replaceChildren()
 for(const line of state.items){
  const row=document.createElement('div'),text=document.createElement('div'),item=menu.get(line.product)
  row.className='order-line'
  text.textContent=item.name
  const details=document.createElement('small')
  details.textContent=[...line.choices.map(k=>menu.get(k).name),money(item.price*line.qty)].join(' · ')
  text.append(details)
  row.append(text,step(line.qty,item.name,n=>{
    line.qty=n;state.items=state.items.filter(i=>i.qty);change()
    if(!count())panel.close()
  },0,count()>=100?line.qty:30))
  list.append(row)
 }
 $('#sum').textContent=money(total())
 $('#weight').hidden=!state.items.some(i=>menu.get(i.product).name.includes('за 100 г'))
 $('#note').value=state.note
 $('#allergies').value=state.allergies
 $('#unlinked').hidden=linked
 send.hidden=!linked
}
function openCart(){
 $('#receipt').hidden=true;$('#order-body').hidden=false
 render()
 panel.showModal();panel.scrollTop=0
}
cart.onclick=openCart
for(const field of ['note','allergies']){
 $('#'+field).oninput=e=>{
  state[field]=e.target.value
  state.id=crypto.randomUUID()
  save()
  info.textContent=''
 }
}
panel.oncancel=e=>{if(busy)e.preventDefault()}
for(const close of document.querySelectorAll('.order-close'))close.onclick=()=>{if(!busy)close.closest('dialog').close()}
send.onclick=async()=>{
 if(!linked||busy||!count())return
 busy=true
 $('#controls').disabled=true
 send.textContent='Отправляем…'
 info.textContent=''
 let message='Нет подтверждения доставки. Уточните у официанта или повторите отправку без изменений.'
 try{
  const result=await fetch(api,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...state,table,key,total:total()}),signal:AbortSignal.timeout(18000)})
  const data=await result.json()
  if(result.ok&&data.status==='sent'){
   $('#receipt').textContent='Заказ №'+state.id.slice(0,8).toUpperCase()+' отправлен персоналу. '+title+' · '+money(total())
   $('#receipt').hidden=false;$('#order-body').hidden=true
   state={items:[],guests:state.guests,note:'',allergies:'',id:crypto.randomUUID()}
   save();render();panel.scrollTop=0
   return
  }
  message=({
    unknown:'Telegram не подтвердил доставку. Уточните у официанта статус заказа №'+state.id.slice(0,8).toUpperCase()+'.',
    pending:'Заказ обрабатывается. Подождите несколько секунд и повторите отправку без изменений.',
    changed:'Состав заказа изменился. Уточните статус у официанта.',
    table:'Сканируйте QR-код на вашем столе.',invalid:'Проверьте состав заказа и обновите меню.',limit:'Слишком много заказов. Подождите минуту или обратитесь к официанту.',failed:'Заказ не отправлен. Обратитесь к официанту.',offline:'Отправка недоступна. Покажите заказ официанту.'})[data.status]||message
 }catch{}finally{
  busy=false;$('#controls').disabled=false
  send.textContent='Отправить заказ'
 }
 info.textContent=message
 info.scrollIntoView({block:'nearest'})
}
render()
})()
