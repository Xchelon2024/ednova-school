import {
  LayoutDashboard,
  ClipboardCheck,
  FileSpreadsheet,
  MessageSquare,
  GraduationCap,
  Users,
  BookOpen,
  ArrowUpRight,
  Wallet,
  FileText,
  Settings,
  Mail, Clock,
  NotebookPen,
} from 'lucide-react'
import { ADMINS, LEADERS, MONEY, STAFF_MANAGERS, STUDENT_VIEWERS, TEACHING } from './auth/roles'

// One entry per module. `legacy` is the existing Django page, so people can
// keep working there until the React version of that module is ready.
export const navGroups = [
  {
    label: 'Daily work',
    items: [
      { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
      {
        to: '/attendance', roles: ADMINS, // teachers take their register from My classes
        label: 'Attendance',
        icon: ClipboardCheck,
        legacy: '/attendance/',
        blurb: 'Take the register for each class and review past days.',
        planned: ['Class register in one tap per student', 'Absence history by student', 'Daily summary for the head teacher'],
      },
      {
        to: '/my-classes', roles: ['TEACHER'],
        label: 'My classes',
        icon: Users,
        legacy: '/staff/dashboard/',
        blurb: 'Your class, your students and the subjects you teach.',
        planned: ['Your class and its students', 'Today’s register', 'Subjects you teach'],
      },
      {
        to: '/results', roles: [...TEACHING, 'STUDENT'],
        label: 'Results',
        icon: FileSpreadsheet,
        legacy: '/results/',
        blurb: 'Enter scores, check progress and publish result sheets.',
        planned: ['Score entry grid for each subject', 'Class result sheets', 'Domain and behaviour assessments'],
      },

      {
        to: '/schemes', roles: [...ADMINS, 'TEACHER'],
        label: 'Scheme of work',
        icon: NotebookPen,
        legacy: '/academics/',
        blurb: 'Weekly topics and recommended books for each subject.',
        planned: [],
      },
      {
        to: '/staff-messages', roles: TEACHING,
        label: 'Staff messages',
        icon: Mail,
        legacy: '/messages/',
        blurb: 'Messages between the school office and teachers.',
        planned: [],
      },
      {
        to: '/clock-in', roles: [...LEADERS, 'TEACHER', 'ACCOUNTANT'],
        label: 'Clock in',
        icon: Clock,
        legacy: '/staff/',
        blurb: 'Staff arrival and departure times.',
        planned: [],
      },


      {
        to: '/messages', roles: [...ADMINS, 'STUDENT'],
        label: 'Messages',
        icon: MessageSquare,
        legacy: '/messages/',
        blurb: 'Read and reply to messages between staff, students and parents.',
        planned: ['Inbox with unread count', 'Conversation threads', 'Announcements to a class or the whole school'],
      },
    ],
  },
  {
    label: 'School',
    items: [
      {
        to: '/students', roles: STUDENT_VIEWERS,
        label: 'Students',
        teacherLabel: 'My students',
        icon: GraduationCap,
        legacy: '/students/',
        blurb: 'Admissions, student profiles and class lists.',
        planned: ['Searchable student list with filters', 'Student profile with results and fees', 'Bulk upload from a spreadsheet'],
      },
      {
        to: '/staff', roles: STAFF_MANAGERS,
        label: 'Staff',
        icon: Users,
        legacy: '/staff/',
        blurb: 'Teachers, class teachers and subject assignments.',
        planned: ['Staff directory', 'Subject and class assignments', 'Class teachers'],
      },
      {
        to: '/academics', roles: LEADERS,
        label: 'Academics',
        icon: BookOpen,
        legacy: '/academics/',
        blurb: 'Sessions, terms, classes, arms and subjects.',
        planned: ['Session and term setup', 'Classes and arms', 'Subjects for each class'],
      },
      {
        to: '/promotions', roles: LEADERS,
        label: 'Promotions',
        icon: ArrowUpRight,
        legacy: '/promotions/',
        blurb: 'Move students up a class at the end of the session.',
        planned: ['Promotion criteria', 'Bulk promotion with a preview', 'Transfer log'],
      },
    ],
  },
  {
    label: 'Money and reports',
    items: [
      {
        to: '/finance', roles: MONEY,
        label: 'Finance',
        icon: Wallet,
        legacy: '/finance/',
        blurb: 'Fee structures, invoices, payments and outstanding balances.',
        planned: ['Fee structures by class', 'Invoices and receipts', 'Outstanding fees report'],
      },
      {
        to: '/reports', roles: [...TEACHING, 'STUDENT'],
        label: 'Reports',
        icon: FileText,
        legacy: '/reports/',
        blurb: 'Report cards and annual reports, ready to print.',
        planned: ['Report card for one student or a whole class', 'Annual report', 'PDF download'],
      },
    ],
  },
]

export const settingsItem = {
  to: '/settings', roles: ADMINS,
  label: 'Settings',
  icon: Settings,
  legacy: '/core/',
  blurb: 'School details, calendar and account settings.',
  planned: ['School profile and logo', 'School calendar', 'Change password'],
}

export const allPages = [...navGroups.flatMap((g) => g.items), settingsItem]
