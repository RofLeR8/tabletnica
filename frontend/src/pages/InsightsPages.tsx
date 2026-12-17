import { useCallback, useEffect, useMemo, useState } from 'react';
import { CalendarDays, CheckCircle2, ChevronLeft, ChevronRight, Clock3, XCircle } from 'lucide-react';
import { useToast } from '../contexts/ToastContext';
import { intakeApi, medicineApi, type Intake, type IntakeStatistics, type Medicine, type User } from '../services/api';
import './InsightsPages.css';

const localDateKey = (date: Date, timezone: string) =>
  new Intl.DateTimeFormat('sv-SE', { timeZone: timezone }).format(date);

const shiftDate = (date: string, offset: number) => {
  const value = new Date(`${date}T12:00:00Z`);
  value.setUTCDate(value.getUTCDate() + offset);
  return value.toISOString().slice(0, 10);
};

const formatDate = (date: string, timezone: string) =>
  new Intl.DateTimeFormat('ru-RU', {
    weekday: 'long', day: 'numeric', month: 'long', timeZone: timezone,
  }).format(new Date(`${date}T12:00:00Z`));

const statusText: Record<Intake['status'], string> = {
  pending: 'Ожидает', taken: 'Принято', skipped: 'Пропущено', unconfirmed: 'Не принято',
};

export function SchedulePage({ user }: { user: User }) {
  const { showToast } = useToast();
  const [date, setDate] = useState(() => localDateKey(new Date(), user.timezoneName));
  const [intakes, setIntakes] = useState<Intake[]>([]);
  const [medicines, setMedicines] = useState<Medicine[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [dayIntakes, activeMedicines] = await Promise.all([
        intakeApi.list(date), medicineApi.list(),
      ]);
      setIntakes(dayIntakes.sort((a, b) => a.scheduledTime.localeCompare(b.scheduledTime)));
      setMedicines(activeMedicines);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Не удалось загрузить расписание');
    } finally {
      setLoading(false);
    }
  }, [date]);

  useEffect(() => { void load(); }, [load]);

  async function updateIntake(item: Intake, action: 'taken' | 'skipped') {
    try {
      if (item.status === 'unconfirmed') await intakeApi.correct(item.id, action);
      else await intakeApi.action(item.id, action);
      await load();
      showToast(action === 'taken' ? 'Приём отмечен' : 'Приём пропущен', 'success');
    } catch (reason) {
      showToast(reason instanceof Error ? reason.message : 'Не удалось обновить приём', 'error');
    }
  }

  const medicineById = useMemo(() => new Map(medicines.map(medicine => [medicine.id, medicine])), [medicines]);
  const today = localDateKey(new Date(), user.timezoneName);
  const lastSupportedDate = shiftDate(today, 30);

  return <main className="insights-page">
    <header className="insights-heading">
      <div>
        <p className="insights-eyebrow">План на день</p>
        <h1>Расписание</h1>
        <p>Приёмы активных препаратов на выбранную дату.</p>
      </div>
    </header>

    <div className="schedule-date panel">
      <button className="schedule-date__step" type="button" aria-label="Предыдущий день" onClick={() => setDate(value => shiftDate(value, -1))}><ChevronLeft size={20}/></button>
      <div className="schedule-date__label"><CalendarDays size={18}/><span>{date === today ? 'Сегодня' : formatDate(date, user.timezoneName)}</span></div>
      <input aria-label="Дата расписания" type="date" value={date} max={lastSupportedDate} onChange={event => setDate(event.target.value)} />
      <button className="schedule-date__step" type="button" aria-label="Следующий день" disabled={date >= lastSupportedDate} onClick={() => setDate(value => shiftDate(value, 1))}><ChevronRight size={20}/></button>
    </div>

    {error && <div className="notice error">{error}</div>}
    {loading ? <div className="insights-loading">Загружаем расписание…</div> : intakes.length ? <div className="schedule-list">
      {intakes.map(item => {
        const medicine = medicineById.get(item.medicineId);
        const time = new Intl.DateTimeFormat('ru-RU', { hour: '2-digit', minute: '2-digit', timeZone: user.timezoneName }).format(new Date(item.scheduledTime));
        const canResolve = item.status === 'pending' || item.status === 'unconfirmed';
        return <article className="schedule-item" key={item.id}>
          <time className="schedule-item__time">{time}</time>
          <span className="schedule-item__color" style={{ background: medicine?.color ?? '#6a4bb5' }} />
          <div className="schedule-item__body">
            <h2>{item.medicineName}</h2>
            <p>{item.intakeQuantity} {item.intakeUnit}{medicine?.instruction ? ` · ${medicine.instruction}` : ''}</p>
          </div>
          <span className={`schedule-status schedule-status--${item.status}`}>{statusText[item.status]}</span>
          {canResolve && <div className="schedule-item__actions">
            <button type="button" className="schedule-action schedule-action--taken" onClick={() => void updateIntake(item, 'taken')}>Принял(а)</button>
            <button type="button" className="schedule-action" onClick={() => void updateIntake(item, 'skipped')}>Пропустить</button>
          </div>}
        </article>;
      })}
    </div> : <section className="insights-empty panel"><CalendarDays size={32}/><h2>На этот день приёмов нет</h2><p>Выберите другую дату или добавьте расписание для лекарства.</p></section>}
  </main>;
}

export function StatisticsPage() {
  const [statistics, setStatistics] = useState<IntakeStatistics | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    intakeApi.statistics()
      .then(value => { if (active) setStatistics(value); })
      .catch(reason => { if (active) setError(reason instanceof Error ? reason.message : 'Не удалось загрузить статистику'); });
    return () => { active = false; };
  }, []);

  return <main className="insights-page">
    <header className="insights-heading">
      <div>
        <p className="insights-eyebrow">За всё время</p>
        <h1>Статистика</h1>
        <p>Следите за регулярностью приёма лекарств.</p>
      </div>
    </header>
    {error && <div className="notice error">{error}</div>}
    {!statistics ? <div className="insights-loading">Загружаем статистику…</div> : <>
      <section className="stat-hero">
        <CheckCircle2 size={32}/>
        <div><strong>{statistics.percentage}%</strong><span>соблюдение расписания</span></div>
      </section>
      <section className="stats-grid" aria-label="Итоги приёмов">
        <article><CheckCircle2/><strong>{statistics.taken}</strong><span>Принято</span></article>
        <article><XCircle/><strong>{statistics.skipped}</strong><span>Пропущено</span></article>
        <article><Clock3/><strong>{statistics.missed}</strong><span>Не принято</span></article>
        <article><CalendarDays/><strong>{statistics.total}</strong><span>Всего приёмов</span></article>
      </section>
      {statistics.total === 0 && <p className="insights-empty-note">Когда появятся отметки, здесь будет статистика по всем приёмам.</p>}
    </>}
  </main>;
}
