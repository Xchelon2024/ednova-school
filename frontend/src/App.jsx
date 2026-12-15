import { Route, Routes } from 'react-router'
import AppShell from './components/AppShell'
import { RequireAuth, RequireRole } from './auth/Guards'
import Attendance from './pages/Attendance'
import AttendanceHistory from './pages/AttendanceHistory'
import AttendanceRegister from './pages/AttendanceRegister'
import Dashboard from './pages/Dashboard'
import Login from './pages/Login'
import ModulePage from './pages/ModulePage'
import NotFound from './pages/NotFound'
import StudentForm from './pages/StudentForm'
import StudentImport from './pages/StudentImport'
import StudentProfile from './pages/StudentProfile'
import Students from './pages/Students'
import { ADMINS, ATTENDANCE_ROLES, STUDENT_VIEWERS } from './auth/roles'
import { allPages } from './nav'

// Modules already rebuilt in React. Everything else shows a stand-in that links to the current page.
const built = { '/students': Students, '/attendance': Attendance }

export default function App() {
  return (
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
          <Route path="*" element={<NotFound />} />
        </Route>
      </Route>
    </Routes>
  )
}
