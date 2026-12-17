import { useEffect, useState } from 'react';
import api from '../api/client';

/** Server feature switches (backend/.env). SHAP analysis can be turned off without removing it. */
export interface Features { shap_analysis: boolean }

let cached: Features | null = null;
let pending: Promise<Features> | null = null;

const load = (): Promise<Features> => {
  if (cached) return Promise.resolve(cached);
  if (!pending) {
    pending = api.get('/health')
      .then(r => (cached = { shap_analysis: r.data?.features?.shap_analysis !== false }))
      .catch(() => (cached = { shap_analysis: false }));
  }
  return pending;
};

export const useFeatures = (): Features | null => {
  const [f, setF] = useState<Features | null>(cached);
  useEffect(() => { if (!cached) load().then(setF); }, []);
  return f;
};
