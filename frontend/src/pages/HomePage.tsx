import React from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { MedicineCarousel } from '../components/MedicineCarousel/MedicineCarousel';
import { ActionPanel } from '../components/ActionPanel/ActionPanel';
import { useMedicines } from '../contexts/MedicinesContext';
import { useToast } from '../contexts/ToastContext';
import { intakeApi, type Intake, type User } from '../services/api';
import './HomePage.css';

export const HomePage: React.FC<{ user: User }> = ({ user }) => {
  const { medicines, loading } = useMedicines();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const notificationIntakeId = searchParams.get('intakeId') ?? '';
  const [intakes, setIntakes] = React.useState<Intake[]>([]);
  const [busy, setBusy] = React.useState(false);
  const [currentMedicineId, setCurrentMedicineId] = React.useState('');
  const handleCurrentChange = React.useCallback((id: string) => setCurrentMedicineId(id), []);

  const refreshIntakes = React.useCallback(async () => {
    const date = new Intl.DateTimeFormat('sv-SE', { timeZone: user.timezoneName }).format(new Date());
    try { setIntakes(await intakeApi.list(date)); } catch (error) { console.error('Не удалось загрузить приёмы', error); }
  }, [user.timezoneName]);
  React.useEffect(() => { void refreshIntakes(); const timer = window.setInterval(() => { if (document.visibilityState === 'visible') void refreshIntakes(); }, 30000); return () => window.clearInterval(timer); }, [refreshIntakes]);

  const notifiedIntake = intakes.find(item => item.id === notificationIntakeId);
  const nextIntake = (medicineId: string) => {
    if (notifiedIntake?.medicineId === medicineId && notifiedIntake.status === 'pending') return notifiedIntake;
    return intakes.filter(item => item.medicineId === medicineId && item.status === 'pending').sort((a,b) => a.scheduledTime.localeCompare(b.scheduledTime))[0];
  };
  const takeIntake = async (item: Intake) => { setBusy(true); try { await intakeApi.action(item.id, 'taken'); await refreshIntakes(); showToast('Приём отмечен', 'success'); } catch { showToast('Не удалось сохранить приём', 'error'); } finally { setBusy(false); } };
  const secondary = async (item: Intake, action: 'skip' | 'postpone') => { let delay: number | undefined; if (action === 'postpone') { const raw = window.prompt('Через сколько минут напомнить?', '15'); if (raw === null) return; delay = Number(raw); if (!Number.isInteger(delay) || delay < 1 || delay > 1440) { showToast('Введите число минут от 1 до 1440', 'error'); return; } } setBusy(true); try { await intakeApi.action(item.id, action === 'skip' ? 'skipped' : 'snooze', delay); await refreshIntakes(); showToast(action === 'skip' ? 'Приём пропущен' : 'Напоминание отложено', 'success'); } catch { showToast('Не удалось сохранить действие', 'error'); } finally { setBusy(false); } };

  const handleDetails = (medicineId: string) => {
    navigate(`/medicines/${medicineId}/edit`);
  };

  if (loading) {
    return (
      <div className="home-page home-page--loading">
        <div className="home-page__loader">Загрузка...</div>
      </div>
    );
  }

  return (
    <div className="home-page">
      <main className="home-page__content">
        {intakes.filter(item => item.status === 'pending').length > 0 && <div className="home-page__today">Сегодня ожидают приёма: <b>{intakes.filter(item => item.status === 'pending').length}</b></div>}
        <MedicineCarousel
          medicines={medicines}
          selectedMedicineId={notifiedIntake?.medicineId}
          onTaken={() => {}}
          onDetails={handleDetails}
          getIntake={nextIntake}
          onTakenIntake={takeIntake}
          onSecondaryAction={secondary}
          onCurrentChange={handleCurrentChange}
        />
      </main>

      <ActionPanel
        disabled={busy}
        hasPending={Boolean(currentMedicineId && nextIntake(currentMedicineId))}
        onTaken={() => { const current = nextIntake(currentMedicineId); if (current) void takeIntake(current); }}
        onSecondaryAction={(action) => { const current = nextIntake(currentMedicineId); if (current) void secondary(current, action); }}
      />
    </div>
  );
};
