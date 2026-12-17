import { useEffect, useState, type FormEvent } from 'react';
import { BrowserRouter, Link, Navigate, Route, Routes, useNavigate, useParams } from 'react-router-dom';
import { api, authApi, intakeApi, medicineApi, pharmApi, type GRLSRecord, type Intake, type Medicine, type MedicineInput, type User } from './services/api';
import { Layout } from './components/Layout/Layout';
import { HomePage } from './pages/HomePage';
import { SchedulePage, StatisticsPage } from './pages/InsightsPages';
import { useMedicines } from './contexts/MedicinesContext';
import { ColorPicker } from './components/UI/ColorPicker/ColorPicker';
import './styles/global.css';
import './mvp.css';
import './styles/global.css';
import './mvp.css';
import './styles/global.css';
import './mvp.css';

function AuthPage({ onLogin }: { onLogin: (user: User) => void }) {
  const [register, setRegister] = useState(false);
  const [email, setEmail] = useState(''); const [password, setPassword] = useState('');
  const [error, setError] = useState(''); const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError('');
    try {
      const result = register
        ? await authApi.register(email, password, Intl.DateTimeFormat().resolvedOptions().timeZone || 'Europe/Moscow')
        : await authApi.login(email, password);
      onLogin(result.user);
    } catch (e) { setError(e instanceof Error ? e.message : 'Не удалось войти'); }
    finally { setBusy(false); }
  }
  return <main className="auth"><form className="panel auth__panel" onSubmit={submit}>
    <div className="brand-mark">Т</div><h1>Таблетница</h1><p>Расписание приёма лекарств и напоминания</p>
    <label>Email<input type="email" autoComplete="email" required value={email} onChange={e => setEmail(e.target.value)} /></label>
    <label>Пароль<input type="password" autoComplete={register ? 'new-password' : 'current-password'} minLength={8} required value={password} onChange={e => setPassword(e.target.value)} /></label>
    {error && <p className="error">{error}</p>}<button className="button primary" disabled={busy}>{busy ? 'Подождите…' : register ? 'Создать аккаунт' : 'Войти'}</button>
    <button className="link-button" type="button" onClick={() => { setRegister(!register); setError(''); }}>{register ? 'Уже есть аккаунт? Войти' : 'Создать аккаунт'}</button>
  </form></main>;
}

function Shell({ user, onLogout, onTimezoneChange }: { user: User; onLogout: () => void; onTimezoneChange:(user:User)=>void }) {
  return <div className="app-shell"><Routes><Route element={<Layout onLogout={onLogout}/> }>
    <Route path="/" element={<HomePage user={user}/>}/>
    <Route path="/medicines" element={<MedicinesPage user={user}/>} />
    <Route path="/medicines/new" element={<MedicineFormPage user={user}/>} />
    <Route path="/medicines/:id/edit" element={<MedicineFormPage user={user}/>} />
    <Route path="/history" element={<HistoryPage user={user}/>} />
    <Route path="/schedule" element={<SchedulePage user={user}/>} />
    <Route path="/statistics" element={<StatisticsPage/>} />
    <Route path="/settings" element={<SettingsPage user={user} onTimezoneChange={onTimezoneChange}/>} />
    <Route path="/intakes/:id" element={<IntakePage user={user}/>} />
    <Route path="*" element={<Navigate to="/" replace/>}/>
  </Route></Routes>
    <DeviceNotificationPrompt />
    <footer>Данные хранятся в вашем аккаунте. Информация ГРЛС отображается как справочная.</footer>
  </div>;
}

function DeviceNotificationPrompt(){const[ready,setReady]=useState(false);const[enabled,setEnabled]=useState(false);useEffect(()=>{let active=true;if(!('serviceWorker'in navigator&&'PushManager'in window&&'Notification'in window)){setReady(true);return;}const refresh=()=>{if(Notification.permission!=='granted'){setEnabled(false);setReady(true);return;}navigator.serviceWorker.ready.then(registration=>registration.pushManager.getSubscription()).then(subscription=>{if(active){setEnabled(Boolean(subscription));setReady(true);}}).catch(()=>{if(active)setReady(true);});};const changed=()=>refresh();window.addEventListener('pill:push-changed',changed);const timeout=window.setTimeout(()=>{if(active)setReady(true);},2000);refresh();return()=>{active=false;window.clearTimeout(timeout);window.removeEventListener('pill:push-changed',changed);};},[]);if(!ready||enabled||!('Notification'in window))return null;const denied=Notification.permission==='denied';return <div className="notification-prompt"><span>{denied?'Уведомления для этого сайта запрещены в браузере.':'Включите напоминания на этом устройстве, чтобы получать push, когда приложение закрыто.'}</span><Link className="button quiet" to="/settings">{denied?'Открыть настройки':'Настроить уведомления'}</Link></div>;}


function Status({ value }: { value: Intake['status'] }) { const labels = { pending: 'Ожидает', taken: 'Принято', skipped: 'Пропущено', unconfirmed: 'Не подтверждено' }; return <span className={`status status--${value}`}>{labels[value]}</span>; }

function MedicinesPage({user}:{user:User}) {
  const [items,setItems]=useState<Medicine[]>([]); const [error,setError]=useState('');
  const {deleteMedicine}=useMedicines();
  async function load(){try{setItems(await medicineApi.list());}catch(e){setError(e instanceof Error?e.message:'Ошибка загрузки');}}
  useEffect(()=>{void load();const timer=window.setInterval(()=>{if(document.visibilityState==='visible')void load();},30_000);return()=>window.clearInterval(timer);},[]);
  async function archive(item:Medicine){if(!window.confirm(`Переместить «${item.name}» в архив? История приёмов сохранится.`))return;try{await deleteMedicine(item.id);await load();}catch(e){setError(e instanceof Error?e.message:'Ошибка');}}
  return <main className="content"><div className="page-heading"><div><p className="eyebrow">Ваш список</p><h1>Лекарства</h1><p>Проверка статуса ГРЛС выполняется при открытии списка.</p></div><Link className="button primary" to="/medicines/new">Добавить лекарство</Link></div>{error&&<div className="notice error">{error}</div>}{items.length===0?<section className="panel empty"><p>Пока нет лекарств.</p></section>:<div className="medicine-grid">{items.map(m=><article className="panel medicine" key={m.id}><div className="medicine__top"><span className="medicine-dot" style={{background:m.color}}/><div><h2>{m.name}</h2><p>{m.dosage?`${m.dosage} ${m.dosageUnit??''} · `:''}{m.quantity} {m.quantityUnit}</p></div></div><p>{m.times.join(' · ')} · {m.frequency==='daily'?'каждый день':'по выбранным дням'}</p><div className="registry"><StatusRegistry medicine={m}/>{m.registryCheckedAt&&<small>Проверено {new Date(m.registryCheckedAt).toLocaleString('ru-RU',{timeZone:user.timezoneName})}</small>}</div>{m.dosageForms&&<details><summary>Сведения ГРЛС</summary><p>{m.dosageForms}</p></details>}<div className="actions"><Link className="button quiet" to={`/medicines/${m.id}/edit`}>Изменить</Link><button className="link-button danger-text" onClick={()=>void archive(m)}>В архив</button></div></article>)}</div>}</main>;
}
function StatusRegistry({medicine}:{medicine:Medicine}) {const label=medicine.registryState==='active'?'ГРЛС · действующий':medicine.registryState==='inactive'?`ГРЛС · ${medicine.registryStatus??'не действует'}`:medicine.registryState==='unknown'?`ГРЛС · статус «${medicine.registryStatus??'неизвестен'}»`:'Не связано с ГРЛС';return <span className={`registry__state registry__state--${medicine.registryState}`}>{label}</span>;}

const emptyInput = (timezoneName:string): MedicineInput => ({name:'',description:'',dosage:null,dosageUnit:'мг',quantity:1,quantityUnit:'таблетка',instruction:'',color:'#6A4BB5',reminderBefore:15,times:['09:00'],frequency:'daily',specificDays:[],startDate:new Intl.DateTimeFormat('sv-SE',{timeZone:timezoneName}).format(new Date()),endDate:null});
const MEDICINE_COLORS = ['#6A4BB5','#8B5CF6','#EC4899','#EF4444','#F97316','#F59E0B','#22C55E','#14B8A6','#0EA5E9','#64748B'];
function MedicineFormPage({user}:{user:User}){
  const {id}=useParams(); const navigate=useNavigate(); const [form,setForm]=useState<MedicineInput>(()=>emptyInput(user.timezoneName)); const [loaded,setLoaded]=useState(!id); const [q,setQ]=useState(''); const [suggestions,setSuggestions]=useState<string[]>([]); const [records,setRecords]=useState<GRLSRecord[]>([]); const [selected,setSelected]=useState<GRLSRecord|null>(null); const [error,setError]=useState(''); const [busy,setBusy]=useState(false);
  const {createMedicine,updateMedicine}=useMedicines();
  useEffect(()=>{if(!id)return;medicineApi.get(id).then(m=>{setForm({name:m.name,description:m.description,dosage:m.dosage,dosageUnit:m.dosageUnit,quantity:m.quantity,quantityUnit:m.quantityUnit,instruction:m.instruction,color:m.color,reminderBefore:m.reminderBefore,grlsRecordId:m.grlsRecordId,tradeName:m.tradeName,innName:m.innName,manufacturer:m.manufacturer,dosageForms:m.dosageForms,packageDescription:m.packageDescription,times:m.times,frequency:m.frequency,specificDays:m.specificDays,startDate:m.startDate,endDate:m.endDate});setLoaded(true);}).catch(e=>{setError(e.message);setLoaded(true);});},[id]);
  useEffect(()=>{if(q.trim().length<2){setSuggestions([]);return;}const timer=setTimeout(()=>{pharmApi.suggestions(q).then(r=>setSuggestions(r.items.map(i=>i.name))).catch(e=>setError(e.message));},250);return()=>clearTimeout(timer);},[q]);
  function set<K extends keyof MedicineInput>(key:K,value:MedicineInput[K]){setForm(prev=>({...prev,[key]:value}));}
  async function searchRecords(term=q){try{setError('');setRecords((await pharmApi.records(term,true)).items.filter(record => ['действующий','изменённый','выдано по правилам еаэс','действует на подтверждении государственной регистрации'].includes(record.status.trim().toLocaleLowerCase('ru-RU'))));}catch(e){setError(e instanceof Error?e.message:'Не удалось получить ГРЛС');}}
  function chooseRecord(record:GRLSRecord){setSelected(record);setForm(prev=>({...prev,name:record.tradeName||record.innName||prev.name,tradeName:record.tradeName,innName:record.innName,manufacturer:record.holder?.name??'',grlsRecordId:record.id,dosageForms:record.dosageForms}));setRecords([]);setSuggestions([]);}
  async function submit(e:FormEvent){e.preventDefault();setBusy(true);setError('');try{const payload={...form,times:form.times.filter(Boolean),specificDays:form.frequency==='daily'?[]:form.specificDays};if(!payload.times.length)throw new Error('Добавьте хотя бы одно время приёма');if(id)await updateMedicine(id,payload);else await createMedicine(payload);navigate('/medicines');}catch(e){setError(e instanceof Error?e.message:'Ошибка сохранения');}finally{setBusy(false);}}
  if(!loaded)return <main className="content">Загрузка…</main>;
  const week=['Пн','Вт','Ср','Чт','Пт','Сб','Вс'];
  return <main className="content narrow"><div className="page-heading"><div><p className="eyebrow">Настройка</p><h1>{id?'Изменить лекарство':'Добавить лекарство'}</h1></div><Link className="link-button" to="/medicines">Назад</Link></div>{error&&<div className="notice error">{error}</div>}
    <section className="panel"><h2>Найти в ГРЛС</h2><p>Выберите торговое название или МНН, затем конкретную регистрационную запись. Если препарат не найден, заполните форму вручную.</p>{form.grlsRecordId&&<div className="notice">Сейчас связано: {form.tradeName||form.innName||form.name} · ID {form.grlsRecordId} <button type="button" className="link-button" onClick={()=>{set('grlsRecordId',null);set('tradeName',null);set('innName',null);set('manufacturer',null);set('dosageForms',null);setSelected(null);}}>Отвязать</button></div>}<div className="inline"><input placeholder="Например, бисопролол" value={q} onChange={e=>{setQ(e.target.value);setForm(prev=>({...prev,name:e.target.value,grlsRecordId:null,tradeName:null,innName:null,manufacturer:null,dosageForms:null}));setSelected(null);}}/><button className="button quiet" type="button" onClick={()=>void searchRecords()}>Искать записи</button></div>{suggestions.length>0&&<div className="suggestions">{suggestions.map((s,i)=><button type="button" key={`${s}-${i}`} onClick={()=>{setQ(s);setForm(prev=>({...prev,name:s,grlsRecordId:null,tradeName:null,innName:null,manufacturer:null,dosageForms:null}));setSelected(null);void searchRecords(s);}}>{s}</button>)}</div>}{records.length>0&&<div className="record-list">{records.map(r=><button className="record" type="button" key={r.id} onClick={()=>chooseRecord(r)}><b>{r.tradeName||r.innName||'Без названия'} · {r.status}</b><span>{r.registrationNumber??'Рег. номер не указан'} · {r.holder?.name??'Держатель не указан'}</span><small>{r.dosageForms}</small></button>)}</div>}{selected&&<p className="success">Выбрана запись № {selected.registrationNumber}. Проверьте лекарственную форму и дозировку в полях ниже.</p>}</section>
    <form className="panel form" onSubmit={submit}><h2>Препарат и приём</h2><label>Название<input required maxLength={255} value={form.name} onChange={e=>set('name',e.target.value)}/></label><div className="two"><label>Сила дозировки, как в упаковке<input type="number" step="0.001" min="0.001" required value={form.dosage??''} onChange={e=>set('dosage',e.target.value?Number(e.target.value):null)}/></label><label>Единица<input required value={form.dosageUnit??''} onChange={e=>set('dosageUnit',e.target.value||null)}/></label></div>{form.dosageForms&&<details><summary>Текст записи ГРЛС (проверьте выбранную форму)</summary><p>{form.dosageForms}</p></details>}<div className="two"><label>Количество за один приём<input type="number" required step="0.001" min="0.001" value={form.quantity} onChange={e=>set('quantity',Number(e.target.value))}/></label><label>Единица приёма<input required value={form.quantityUnit} onChange={e=>set('quantityUnit',e.target.value)}/></label></div><ColorPicker label="Цвет пилюли и карточки" colors={MEDICINE_COLORS} value={form.color??'#6A4BB5'} onChange={color=>set('color',color)} allowCustom/><label>Инструкция для себя<textarea value={form.instruction??''} onChange={e=>set('instruction',e.target.value)}/></label>
      <h2>Расписание</h2><label>Повторение<select value={form.frequency} onChange={e=>set('frequency',e.target.value as MedicineInput['frequency'])}><option value="daily">Каждый день</option><option value="selected_days">По выбранным дням</option></select></label>{form.frequency==='selected_days'&&<div className="weekday">{week.map((day,index)=><label key={day}><input type="checkbox" checked={form.specificDays.includes((index+1)%7)} onChange={e=>set('specificDays',e.target.checked?[...form.specificDays,(index+1)%7]:form.specificDays.filter(d=>d!==(index+1)%7))}/>{day}</label>)}</div>}
      <label>Время приёма (можно добавить несколько)</label>{form.times.map((time,index)=><div className="inline" key={index}><input type="time" required value={time} onChange={e=>set('times',form.times.map((v,i)=>i===index?e.target.value:v))}/>{form.times.length>1&&<button type="button" className="link-button" onClick={()=>set('times',form.times.filter((_,i)=>i!==index))}>Удалить</button>}</div>)}<button type="button" className="link-button" onClick={()=>set('times',[...form.times,'12:00'])}>+ Добавить время</button>
      <div className="two"><label>Начало курса<input type="date" required value={form.startDate} onChange={e=>set('startDate',e.target.value)}/></label><label>Окончание курса (необязательно)<input type="date" value={form.endDate??''} onChange={e=>set('endDate',e.target.value||null)}/></label></div><label>Напомнить за (минут)<input type="number" min="0" max="1440" value={form.reminderBefore} onChange={e=>set('reminderBefore',Number(e.target.value))}/></label>{form.grlsRecordId&&<div className="notice">Связано с ГРЛС: {form.tradeName||form.innName||'запись'} · ID {form.grlsRecordId}</div>}<div className="actions"><button className="button primary" disabled={busy}>{busy?'Сохраняем…':'Сохранить лекарство'}</button><Link className="button quiet" to="/medicines">Отмена</Link></div></form>
  </main>;
}

function HistoryPage({user}:{user:User}){const localToday=new Intl.DateTimeFormat('sv-SE',{timeZone:user.timezoneName}).format(new Date());const startDate=new Date(`${localToday}T00:00:00Z`);startDate.setUTCDate(startDate.getUTCDate()-30);const [from,setFrom]=useState(startDate.toISOString().slice(0,10));const [to,setTo]=useState(localToday);const [items,setItems]=useState<Intake[]>([]);const [error,setError]=useState('');async function load(){try{setError('');setItems(await intakeApi.history(from,to));}catch(e){setError(e instanceof Error?e.message:'Ошибка загрузки');}}useEffect(()=>{void load();const timer=window.setInterval(()=>{if(document.visibilityState==='visible')void load();},30_000);return()=>window.clearInterval(timer);},[from,to]);async function correct(item:Intake,status:'taken'|'skipped'){try{await intakeApi.correct(item.id,status);await load();}catch(e){setError(e instanceof Error?e.message:'Ошибка');}}return <main className="content"><div className="page-heading"><div><p className="eyebrow">Журнал</p><h1>История приёмов</h1><p>Неподтверждённые записи можно исправить позже.</p></div></div><div className="panel inline date-range"><label>С даты<input type="date" value={from} onChange={e=>setFrom(e.target.value)}/></label><label>По дату<input type="date" value={to} onChange={e=>setTo(e.target.value)}/></label></div>{error&&<div className="notice error">{error}</div>}{items.length===0?<section className="panel empty">За этот период записей нет.</section>:<div className="intake-list">{items.map(i=><article className="panel intake" key={i.id}><div className="intake__time">{new Date(i.scheduledTime).toLocaleDateString('ru-RU',{day:'numeric',month:'short',timeZone:user.timezoneName})}<br/>{new Date(i.scheduledTime).toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit',timeZone:user.timezoneName})}</div><div className="intake__main"><h2>{i.medicineName}</h2><p>{i.intakeQuantity} {i.intakeUnit}</p></div><Status value={i.status}/>{i.status==='unconfirmed'&&<div className="actions"><button className="button primary" onClick={()=>void correct(i,'taken')}>Принято</button><button className="button quiet" onClick={()=>void correct(i,'skipped')}>Пропущено</button></div>}</article>)}</div>}</main>;}

function IntakePage({user}:{user:User}){const{id}=useParams();const[item,setItem]=useState<Intake|null>(null);const[error,setError]=useState('');useEffect(()=>{if(!id)return;let active=true;const load=()=>intakeApi.get(id).then(value=>{if(active)setItem(value);}).catch(e=>{if(active)setError(e.message);});void load();const timer=window.setInterval(()=>{if(document.visibilityState==='visible')void load();},15_000);return()=>{active=false;window.clearInterval(timer);};},[id]);async function act(action:'taken'|'skipped'|'snooze'){if(!item)return;let delay:number|undefined;if(action==='snooze'){const raw=window.prompt('Через сколько минут напомнить?','15');if(raw===null)return;delay=Number(raw);if(!Number.isInteger(delay)||delay<1){setError('Введите целое число минут больше нуля');return;}}try{setItem(await intakeApi.action(item.id,action,delay));}catch(e){setError(e instanceof Error?e.message:'Ошибка');}}return <main className="content narrow"><Link className="link-button" to="/">← Сегодня</Link>{error&&<div className="notice error">{error}</div>}{!item?<section className="panel">Загрузка приёма…</section>:<section className="panel detail"><p className="eyebrow">{new Date(item.scheduledTime).toLocaleString('ru-RU',{timeZone:user.timezoneName})}</p><h1>{item.medicineName}</h1><p>{item.intakeQuantity} {item.intakeUnit}{item.strengthAmount?` · сила ${item.strengthAmount} ${item.strengthUnit??''}`:''}</p><Status value={item.status}/>{item.status==='pending'&&<div className="actions"><button className="button primary" onClick={()=>void act('taken')}>Принято</button><button className="button quiet" onClick={()=>void act('snooze')}>Отложить</button><button className="button quiet" onClick={()=>void act('skipped')}>Пропустить</button></div>}</section>}</main>;}

function urlBase64ToUint8Array(value:string){const padding='='.repeat((4-value.length%4)%4);const base=(value+padding).replace(/-/g,'+').replace(/_/g,'/');const raw=window.atob(base);return Uint8Array.from([...raw].map(char=>char.charCodeAt(0)));}
function SettingsPage({user,onTimezoneChange}:{user:User;onTimezoneChange:(user:User)=>void}){
  const [message,setMessage]=useState('');const [busy,setBusy]=useState(false);const [timezoneName,setTimezoneName]=useState(user.timezoneName);
    const supported='serviceWorker'in navigator&&'PushManager'in window&&'Notification'in window;
  async function enable(){setBusy(true);setMessage('');try{
    if(!supported)throw new Error('Этот браузер не поддерживает push-уведомления.');
    const{publicKey}=await api<{publicKey:string|null}>('/push/vapid-public-key');
    if(!publicKey)throw new Error('На сервере не настроены VAPID-ключи.');
    const permission=Notification.permission==='granted'?'granted':await Notification.requestPermission();
    if(permission!=='granted')throw new Error('Разрешение не выдано. Проверьте настройки уведомлений браузера.');
    const registration=await navigator.serviceWorker.ready;let subscription=await registration.pushManager.getSubscription();
    if(!subscription)subscription=await registration.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:urlBase64ToUint8Array(publicKey)});
    await api('/push-subscriptions',{method:'POST',body:JSON.stringify({endpoint:subscription.endpoint,keys:subscription.toJSON().keys,deviceName:navigator.userAgent.slice(0,120)})});
    setMessage('Напоминания включены на этом устройстве.');window.dispatchEvent(new CustomEvent('pill:push-changed'));
  }catch(e){setMessage(e instanceof Error?e.message:'Не удалось включить уведомления');}finally{setBusy(false);}}
  async function disable(){setBusy(true);try{
    const registration=await navigator.serviceWorker.ready;const subscription=await registration.pushManager.getSubscription();
    if(subscription){await api('/push-subscriptions',{method:'DELETE',body:JSON.stringify({endpoint:subscription.endpoint})});await subscription.unsubscribe();}
    setMessage('Уведомления отключены на этом устройстве.');window.dispatchEvent(new CustomEvent('pill:push-changed'));
  }catch(e){setMessage(e instanceof Error?e.message:'Не удалось отключить уведомления');}finally{setBusy(false);}}
  async function saveTimezone(){setBusy(true);try{onTimezoneChange(await authApi.updateTimezone(timezoneName));setMessage('Часовой пояс обновлён. Будущие приёмы пересчитаны.');}catch(e){setMessage(e instanceof Error?e.message:'Не удалось сохранить часовой пояс');}finally{setBusy(false);}}
  return <main className="content narrow"><div className="page-heading"><div><p className="eyebrow">Аккаунт</p><h1>Настройки</h1><p>{user.email}</p></div></div>
    <section className="panel"><h2>Уведомления на этом устройстве</h2><p>Разрешение действует отдельно для каждого устройства. После включения напоминания будут приходить, когда приложение закрыто, если браузер и система разрешают фоновые уведомления.</p>
      <div className="actions"><button className="button primary" disabled={busy||!supported} onClick={()=>void enable()}>{busy?'Настраиваем…':'Включить уведомления'}</button><button className="button quiet" disabled={busy||!supported} onClick={()=>void disable()}>Отключить на устройстве</button></div>
      {message&&<p className={message.includes('обновлён')||message.includes('включены')||message.includes('отключены')?'success':'error'}>{message}</p>}{supported&&Notification.permission==='denied'&&<p className="muted">Разрешение запрещено в браузере. Включите его в настройках сайта и попробуйте снова.</p>}
    </section><section className="panel"><h2>Часовой пояс аккаунта</h2><p>Расписание, граница суток и статусы приёмов рассчитываются по этому часовому поясу.</p><label>Часовой пояс IANA<input value={timezoneName} onChange={e=>setTimezoneName(e.target.value)} placeholder="Europe/Moscow"/></label><button className="button quiet" style={{marginTop:12}} disabled={busy||!timezoneName.trim()||timezoneName===user.timezoneName} onClick={()=>void saveTimezone()}>Сохранить часовой пояс</button></section>
  </main>;
}

export default function App(){const[user,setUser]=useState<User|null>(null);const[loading,setLoading]=useState(true);useEffect(()=>{const expired=()=>setUser(null);window.addEventListener('pill:unauthorized',expired);authApi.me().then(setUser).catch(()=>setUser(null)).finally(()=>setLoading(false));return()=>window.removeEventListener('pill:unauthorized',expired);},[]);async function logout(){await authApi.logout().catch(()=>undefined);setUser(null);}return <BrowserRouter>{loading?<main className="auth">Загрузка…</main>:user?<Shell user={user} onLogout={()=>void logout()} onTimezoneChange={setUser}/>:<AuthPage onLogin={setUser}/>}</BrowserRouter>;}
