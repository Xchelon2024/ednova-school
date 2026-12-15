import { createContext, useContext } from 'react'

export const ToastContext = createContext(null)

// const toast = useToast(); toast.success('Register saved', 'JSS 1 A, 8 present'); toast.error('Could not save', 'Try again')
export function useToast() {
  return useContext(ToastContext)
}
