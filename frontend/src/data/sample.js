// Sample data so the dashboard has something to show.
// Stage 3 replaces this with real data from Django.
// Totals on the dashboard (students, present today) are worked out from `register`,
// so the cards always agree with each other.

export const term = 'First term 2026/2027'

export const register = [
  { cls: 'JSS 1A', present: 38, total: 40, marked: true },
  { cls: 'JSS 1B', present: 35, total: 39, marked: true },
  { cls: 'JSS 2A', present: 33, total: 37, marked: true },
  { cls: 'JSS 2B', present: null, total: 36, marked: false },
  { cls: 'JSS 3A', present: 36, total: 36, marked: true },
  { cls: 'SS 1A', present: null, total: 41, marked: false },
  { cls: 'SS 1B', present: 30, total: 34, marked: true },
  { cls: 'SS 2A', present: 28, total: 31, marked: true },
  { cls: 'SS 2B', present: null, total: 29, marked: false },
  { cls: 'SS 3A', present: 25, total: 27, marked: true },
]

export const resultsProgress = [
  { label: 'JSS 1', value: 82 },
  { label: 'JSS 2', value: 64 },
  { label: 'JSS 3', value: 91 },
  { label: 'SS 1', value: 47 },
  { label: 'SS 2', value: 58 },
  { label: 'SS 3', value: 73 },
]

export const averageScores = [
  { label: 'JSS 1', value: 61 },
  { label: 'JSS 2', value: 58 },
  { label: 'JSS 3', value: 66 },
  { label: 'SS 1', value: 52 },
  { label: 'SS 2', value: 57 },
  { label: 'SS 3', value: 63 },
]
export const passMark = 50

export const attendanceWeek = [
  { label: 'Mon', value: 94 },
  { label: 'Tue', value: 93 },
  { label: 'Wed', value: 95 },
  { label: 'Thu', value: 91 },
  { label: 'Fri', value: 92 },
]
export const attendanceTarget = 95

export const fees = { expected: 48_600_000, collected: 31_900_000 }

export const staff = { total: 74, present: 68 }
export const messages = { unread: 12, needReply: 3 }

export const sparks = {
  students: [331, 336, 338, 341, 344, 347, 350],
  attendance: [94, 93, 95, 91, 92, 94, 93, 95, 91, 92],
  fees: [4, 9, 14, 19, 22, 26, 29, 32],
}

export const payments = [
  { receipt: '1048', cls: 'SS 2A', amount: 65000, when: '11:20' },
  { receipt: '1047', cls: 'JSS 1B', amount: 45000, when: '10:52' },
  { receipt: '1046', cls: 'SS 1A', amount: 65000, when: '10:15' },
  { receipt: '1045', cls: 'JSS 3A', amount: 20000, when: '09:40' },
  { receipt: '1044', cls: 'JSS 2A', amount: 45000, when: '09:05' },
]

// Days from today, so the calendar always looks current.
export const events = [
  { title: 'Staff meeting', inDays: 2 },
  { title: 'Mid-term tests begin', inDays: 5 },
  { title: 'Parents and teachers meeting', inDays: 9 },
  { title: 'Term ends', inDays: 21 },
]

export const announcements = [
  { title: 'Mid-term test timetable is published', meta: 'All staff, 2 days ago' },
  { title: 'Uniform inspection on Monday morning', meta: 'All students, 3 days ago' },
  { title: 'Library opens until 5 pm this week', meta: 'All students, 5 days ago' },
]
