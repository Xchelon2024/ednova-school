import { Route, Routes } from 'react-router'
import AppShell from './components/AppShell'
import { RequireAuth, RequireRole } from './auth/Guards'
import Attendance from './pages/Attendance'
import AttendanceHistory from './pages/AttendanceHistory'
import AttendanceRegister from './pages/AttendanceRegister'
import Dashboard from './pages/Dashboard'
import Login from './pages/Login'
import ModulePage from './pages/ModulePage'
import MyClasses from './pages/MyClasses'
import NotFound from './pages/NotFound'
import ClassTeachers from './pages/ClassTeachers'
import PromotionsPage from './pages/PromotionsPage'
import Staff from './pages/Staff'
import StaffForm from './pages/StaffForm'
import StaffProfile from './pages/StaffProfile'
import StaffSubjects from './pages/StaffSubjects'
import StudentForm from './pages/StudentForm'
import StudentImport from './pages/StudentImport'
import StudentProfile from './pages/StudentProfile'
import Students from './pages/Students'
import { ADMINS, ATTENDANCE_ROLES, STAFF_MANAGERS, STUDENT_VIEWERS } from './auth/roles'
import { allPages } from './nav'
import MessagesPage from './pages/MessagesPage'
import ResultsPage from './pages/ResultsPage'
import AcademicsPage from './pages/AcademicsPage'
import FinancePage from './pages/FinancePage'
import ReportsPage from './pages/ReportsPage'  
import StaffMessagesPage from './pages/StaffMessagesPage'
import ClockInPage from './pages/ClockInPage'
import SchemesPage from './pages/SchemesPage'
import ChangePassword from './pages/ChangePassword'


import FloatingCtaBadge from "./components/FloatingCtaBadge";




// Modules already rebuilt in React. Everything else shows a stand-in that links to the current page.

const built = { '/students': Students, '/attendance': Attendance, '/staff': Staff, '/my-classes': MyClasses, '/promotions': PromotionsPage, '/messages': MessagesPage, '/results': ResultsPage, '/academics': AcademicsPage, '/finance': FinancePage, '/reports': ReportsPage, '/staff-messages': StaffMessagesPage, '/clock-in': ClockInPage, '/schemes': SchemesPage }
export default function App() {
  return (
    <>
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppShell />}>
          <Route index element={<Dashboard />} />
          {allPages
            .filter((p) => p.to !== '/')
            .map((p) => {
              const Page = built[p.to] ?? ModulePage
              return (
                <Route
                  key={p.to}
                  path={p.to}
                  element={
                    <RequireRole roles={p.roles} page={p.label}>
                      <Page page={p} />
                    </RequireRole>
                  }
                />
              )
            })}
          <Route
            path="/attendance/class/:armId"
            element={
              <RequireRole roles={ATTENDANCE_ROLES} page="Attendance">
                <AttendanceRegister />
              </RequireRole>
            }
          />
          <Route
            path="/attendance/history"
            element={
              <RequireRole roles={ATTENDANCE_ROLES} page="Attendance">
                <AttendanceHistory />
              </RequireRole>
            }
          />
          <Route
            path="/students/new"
            element={
              <RequireRole roles={ADMINS} page="Admitting students">
                <StudentForm mode="new" />
              </RequireRole>
            }
          />
          <Route
            path="/students/import"
            element={
              <RequireRole roles={ADMINS} page="Importing students">
                <StudentImport />
              </RequireRole>
            }
          />
          <Route
            path="/students/:id/edit"
            element={
              <RequireRole roles={ADMINS} page="Editing students">
                <StudentForm mode="edit" />
              </RequireRole>
            }
          />
          <Route
            path="/students/:id"
            element={
              <RequireRole roles={STUDENT_VIEWERS} page="Students">
                <StudentProfile />
              </RequireRole>
            }
          />
          <Route
            path="/staff/new"
            element={
              <RequireRole roles={STAFF_MANAGERS} page="Adding staff">
                <StaffForm mode="new" />
              </RequireRole>
            }
          />
          <Route
            path="/staff/class-teachers"
            element={
              <RequireRole roles={STAFF_MANAGERS} page="Class teachers">
                <ClassTeachers />
              </RequireRole>
            }
          />
          <Route
            path="/staff/:id/edit"
            element={
              <RequireRole roles={STAFF_MANAGERS} page="Editing staff">
                <StaffForm mode="edit" />
              </RequireRole>
            }
          />
          <Route
            path="/staff/:id/subjects"
            element={
              <RequireRole roles={STAFF_MANAGERS} page="Subjects taught">
                <StaffSubjects />
              </RequireRole>
            }
          />
          <Route
            path="/staff/:id"
            element={
              <RequireRole roles={STAFF_MANAGERS} page="Staff">
                <StaffProfile />
              </RequireRole>
            }
          />
          <Route path="/change-password" element={<ChangePassword />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Route>
    </Routes>

       <FloatingCtaBadge />
    </>
  )
}
