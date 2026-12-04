import type { PlanningInput } from '@/types'

export function defaultPlanningInput(): PlanningInput {
  return {
    timezone: 'Asia/Shanghai', day_start: '09:00', day_end: '20:00', budget_mode: 'estimate',
    day_windows: [], city_segments: [], commitments: [], hotel_stays: [],
    meal_windows: [], opening_windows: [], locks: [], completed_activity_ids: [],
  }
}
