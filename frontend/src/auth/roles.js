// Role groups. The role names match User.Role in apps/accounts/models.py.
// These only decide what the menu and dashboard show. Django still has to check
// permissions on every request, because anyone can edit what runs in their browser.
export const ADMINS = ['SUPER_ADMIN', 'ADMIN']
export const LEADERS = [...ADMINS, 'VICE_PRINCIPAL']
export const TEACHING = [...LEADERS, 'TEACHER']
export const MONEY = [...ADMINS, 'ACCOUNTANT']

// Same people the current Django student pages allow (role_required in apps/students/views.py).
export const STUDENT_VIEWERS = [...ADMINS, 'TEACHER']

// Same people the current Django attendance pages allow. Teachers only get the class they teach.
export const ATTENDANCE_ROLES = [...ADMINS, 'TEACHER']

// Same people the current Django staff pages allow. A teacher only sees their own page (My classes).
export const STAFF_MANAGERS = ADMINS
