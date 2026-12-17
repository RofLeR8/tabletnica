import React, { createContext, useContext, useState, useEffect } from 'react';
import type { ReactNode } from 'react';
import type { Medicine } from '../types';
import { medicineApi, type MedicineInput } from '../services/api';

interface MedicinesContextType {
  medicines: Medicine[];
  loading: boolean;
  error: string | null;
  getAllMedicines: () => Promise<void>;
  getMedicineById: (id: string) => Medicine | undefined;
  createMedicine: (data: MedicineInput) => Promise<Medicine>;
  updateMedicine: (id: string, data: MedicineInput) => Promise<Medicine>;
  deleteMedicine: (id: string) => Promise<void>;
  searchMedicines: (query: string) => Medicine[];
  filterMedicines: (filter: 'all' | 'active' | 'inactive') => Medicine[];
}

const MedicinesContext = createContext<MedicinesContextType | undefined>(undefined);

export const MedicinesProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [medicines, setMedicines] = useState<Medicine[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const getAllMedicines = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await medicineApi.list();
      setMedicines(data as unknown as Medicine[]);
    } catch (err) {
      setError('Ошибка загрузки лекарств');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const getMedicineById = (id: string) => {
    return medicines.find(m => m.id === id);
  };

  const createMedicine = async (data: MedicineInput) => {
    try {
      const newMedicine = await medicineApi.create(data);
      const contextMedicine = newMedicine as unknown as Medicine;
      setMedicines(prev => [contextMedicine, ...prev.filter(item => item.id !== contextMedicine.id)]);
      return contextMedicine;
    } catch (err) {
      setError('Ошибка создания лекарства');
      throw err;
    }
  };

  const updateMedicine = async (id: string, data: MedicineInput) => {
    try {
      const updated = await medicineApi.update(id, data);
      const contextMedicine = updated as unknown as Medicine;
      setMedicines(prev => prev.map(m => m.id === id ? contextMedicine : m));
      return contextMedicine;
    } catch (err) {
      setError('Ошибка обновления лекарства');
      throw err;
    }
  };

  const deleteMedicine = async (id: string) => {
    try {
      await medicineApi.archive(id);
      setMedicines(prev => prev.filter(m => m.id !== id));
    } catch (err) {
      setError('Ошибка удаления лекарства');
      throw err;
    }
  };

  const searchMedicines = (query: string) => {
    const lowerQuery = query.toLowerCase();
    return medicines.filter(m =>
      m.name.toLowerCase().includes(lowerQuery) ||
      m.description.toLowerCase().includes(lowerQuery)
    );
  };

  const filterMedicines = (filter: 'all' | 'active' | 'inactive') => {
    if (filter === 'all') return medicines;
    if (filter === 'active') return medicines.filter(m => m.isActive);
    return medicines.filter(m => !m.isActive);
  };

  useEffect(() => {
    getAllMedicines();
  }, []);

  return (
    <MedicinesContext.Provider
      value={{
        medicines,
        loading,
        error,
        getAllMedicines,
        getMedicineById,
        createMedicine,
        updateMedicine,
        deleteMedicine,
        searchMedicines,
        filterMedicines,
      }}
    >
      {children}
    </MedicinesContext.Provider>
  );
};

export const useMedicines = () => {
  const context = useContext(MedicinesContext);
  if (!context) {
    throw new Error('useMedicines must be used within MedicinesProvider');
  }
  return context;
};
