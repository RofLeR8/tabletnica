import React from 'react';
import type { Medicine } from '../../types';
import type { Intake } from '../../services/api';
import { Check, ChevronDown } from 'lucide-react';
import './MedicineCard.css';

interface MedicineCardProps {
  medicine: Medicine;
  onTaken?: () => void;
  onDetails: () => void;
  intake?: Intake;
  onSecondaryAction?: (intake: Intake, action: 'skip' | 'postpone') => void;
}

export const MedicineCard: React.FC<MedicineCardProps> = ({
  medicine,
  onDetails,
  onTaken,
  intake,
  onSecondaryAction,
}) => {
  const getNextTime = () => {
    const now = new Date();
    const currentTime = now.getHours() * 60 + now.getMinutes();
    
    const nextTime = medicine.times
      .map(time => {
        const [hours, minutes] = time.split(':').map(Number);
        return { time, minutes: hours * 60 + minutes };
      })
      .filter(t => t.minutes > currentTime)
      .sort((a, b) => a.minutes - b.minutes)[0];
    
    return nextTime?.time || medicine.times[0];
  };

  return (
      <div className="medicine-card" style={{ '--medicine-color': medicine.color } as React.CSSProperties}>
      <div className="medicine-card__header">
        <div className="medicine-card__next-time">
          <span className="medicine-card__next-label">{intake ? 'Приём сегодня' : 'Следующий приём'}</span>
          <div className="medicine-card__time">{intake ? new Date(intake.scheduledTime).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' }) : getNextTime()}</div>
        </div>
        {intake && <div className={`medicine-card__status medicine-card__status--${intake.status}`}>{({pending:'Ожидает',taken:'Принято',skipped:'Пропущено',unconfirmed:'Не подтверждено'})[intake.status]}</div>}
        <div className="medicine-card__dosage">
          {medicine.dosage ? `${medicine.dosage} ${medicine.dosageUnit ?? ''}` : `${medicine.quantity} ${medicine.quantityUnit}`}
        </div>
      </div>

      <div className="medicine-card__body">
        <div className="medicine-card__pill">
          <div className="pill-3d" style={{ backgroundColor: medicine.color }}>
            <div className="pill-3d__top"></div>
            <div className="pill-3d__bottom"></div>
          </div>
        </div>
        
        <h2 className="medicine-card__name">{medicine.name}</h2>
        <p className="medicine-card__description">{medicine.description || medicine.instruction || `${medicine.quantity} ${medicine.quantityUnit} за приём`}</p>
      </div>

      <div className="medicine-card__footer">
        <div className="medicine-card__info">
          <div className="medicine-card__quantity">{medicine.times.join(' · ') || 'Время не задано'}</div>
          <div className="medicine-card__instruction">{medicine.frequency === 'daily' ? 'Каждый день' : 'По выбранным дням'}</div>
        </div>
        <button className="medicine-card__details" onClick={onDetails}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="12" cy="12" r="10"/>
            <line x1="12" y1="16" x2="12" y2="12"/>
            <line x1="12" y1="8" x2="12.01" y2="8"/>
          </svg>
          Подробнее
        </button>
      </div>
      {intake?.status === 'pending' && onTaken && <div className="medicine-card__actions"><button className="medicine-card__take" onClick={onTaken}><Check size={19}/> Принял(а)</button><div className="medicine-card__more-wrap"><button className="medicine-card__more" aria-label="Дополнительные действия" onClick={(event) => event.currentTarget.nextElementSibling?.classList.toggle('medicine-card__quick-actions--open')}><ChevronDown size={20}/></button><div className="medicine-card__quick-actions"><button onClick={() => onSecondaryAction?.(intake, 'skip')}>Пропустить</button><button onClick={() => onSecondaryAction?.(intake, 'postpone')}>Отложить</button></div></div></div>}
    </div>
  );
};
