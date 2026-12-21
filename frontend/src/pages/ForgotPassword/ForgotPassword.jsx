import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { MailCheck, Loader2, ArrowLeft } from 'lucide-react'
import AuthShell from '../../components/layout/AuthShell'
import { Field, Input, PasswordInput } from '../../components/common/Field'
import { authService } from '../../services/authService'
import { businessService } from '../../services/businessService'
import { errorMessage } from '../../services/apiClient'

const schema = z.object({
  businessId: z.string().trim().regex(/^FAI-[A-Z0-9]{6}$/i, 'Business ID looks like FAI-7K2M9Q'),
  email: z.string().trim().email('Enter a valid email'),
})

export default function ForgotPassword() {
  const [stage, setStage] = useState('account')
  const [account, setAccount] = useState(null)
  const [otp, setOtp] = useState('')
  const [token, setToken] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [waking, setWaking] = useState(false)
  const [resendAt, setResendAt] = useState(0)
  const [clock, setClock] = useState(Date.now())
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm({ resolver: zodResolver(schema) })
  useEffect(() => {
    const timer = setInterval(() => setClock(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])
  const remaining = Math.max(0, Math.ceil((resendAt - clock) / 1000))
  // Render Free sleeps when idle: start waking it as soon as this page opens.
  useEffect(() => {
    if (businessService.isBackendAwake()) return undefined
    const controller = new AbortController()
    businessService.wakeBackend(controller.signal).catch(() => {})
    return () => controller.abort()
  }, [])

  const send = async (v) => {
    if (busy) return
    setBusy(true); setErr('')
    const payload = { businessId: v.businessId.trim().toUpperCase(), email: v.email.trim().toLowerCase() }
    try {
      if (!businessService.isBackendAwake()) {
        setWaking(true)
        try { await businessService.wakeBackend() } finally { setWaking(false) }
      }
      const res = await authService.forgotPassword(payload)
      setAccount(payload); setOtp(''); setToken(''); setStage('otp')
      setClock(Date.now()); setResendAt(Date.now() + (res.resendAfter ?? 60) * 1000)
    } catch (e) { setErr(errorMessage(e)) }
    finally { setBusy(false) }
  }
  const verify = async (ev) => {
    ev.preventDefault()
    if (busy || !/^\d{6}$/.test(otp)) return
    setBusy(true); setErr('')
    try {
      const res = await authService.verifyForgotPasswordOtp({ ...account, otp })
      if (!res.verified || !res.token) throw new Error('Verification failed')
      setToken(res.token); setOtp(''); setStage('password')
    } catch (e) { setErr(errorMessage(e)) }
    finally { setBusy(false) }
  }
  const reset = async (ev) => {
    ev.preventDefault()
    if (busy) return
    if (newPassword.length < 8 || newPassword.length > 128) { setErr('Use 8 to 128 characters.'); return }
    if (newPassword !== confirmPassword) { setErr('Passwords do not match.'); return }
    setBusy(true); setErr('')
    try {
      const res = await authService.resetPassword({ ...account, token, newPassword, confirmPassword })
      if (!res.success) throw new Error('Password reset failed')
      setToken(''); setNewPassword(''); setConfirmPassword(''); setStage('done')
    } catch (e) { setErr(errorMessage(e)) }
    finally { setBusy(false) }
  }
  const restart = () => { setStage('account'); setAccount(null); setOtp(''); setToken(''); setNewPassword(''); setConfirmPassword(''); setErr('') }
  return (
    <AuthShell title="Reset your password" subtitle="Verify your registered email using a one-time code.">
      {stage === 'account' && (
        <form onSubmit={handleSubmit(send)} className="space-y-5" noValidate>
          <Field label="Business ID" error={errors.businessId?.message}><Input placeholder="FAI-7K2M9Q" className="uppercase" error={errors.businessId} {...register('businessId')} /></Field>
          <Field label="Email" error={errors.email?.message}><Input type="email" placeholder="you@business.com" error={errors.email} {...register('email')} /></Field>
          <button className="btn-primary w-full" disabled={busy || isSubmitting}>{busy ? <><Loader2 size={16} className="animate-spin" />{waking ? 'Connecting to server…' : 'Sending…'}</> : 'Send OTP'}</button>
        </form>
      )}
      {stage === 'otp' && (
        <form onSubmit={verify} className="space-y-5">
          <MailCheck className="mx-auto text-success" size={36} />
          <p className="text-sm text-muted">If an account exists for {account.email}, a six-digit OTP will be sent. Check your inbox and spam folder.</p>
          <Field label="Verification code"><Input inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, ''))} /></Field>
          <button className="btn-primary w-full" disabled={busy || otp.length !== 6}>{busy ? 'Please wait…' : 'Verify OTP'}</button>
          <button type="button" className="btn-outline w-full" disabled={busy || remaining > 0} onClick={() => send(account)}>{remaining ? `Resend in ${remaining}s` : 'Resend OTP'}</button>
          <button type="button" className="text-sm text-primary" disabled={busy} onClick={restart}>Change account details</button>
        </form>
      )}
      {stage === 'password' && (
        <form onSubmit={reset} className="space-y-5">
          <p className="text-sm text-success">Email verified. Choose a new password.</p>
          <Field label="New password"><PasswordInput autoComplete="new-password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} required minLength={8} maxLength={128} /></Field>
          <Field label="Confirm password"><PasswordInput autoComplete="new-password" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} required minLength={8} maxLength={128} /></Field>
          <button className="btn-primary w-full" disabled={busy}>{busy ? 'Updating…' : 'Reset password'}</button>
          <button type="button" className="text-sm text-primary" disabled={busy} onClick={restart}>Start over</button>
        </form>
      )}
      {stage === 'done' && <div className="card p-6 text-center"><MailCheck className="mx-auto text-success" size={36} /><p className="mt-4 font-semibold">Password updated successfully</p><p className="mt-1 text-sm text-muted">You can now log in with your new password.</p></div>}
      {err && <p role="alert" className="mt-4 rounded-xl bg-danger/10 px-3.5 py-2.5 text-sm text-danger">{err}</p>}
      <Link to="/login" className="mt-6 inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline"><ArrowLeft size={14} />Back to login</Link>
    </AuthShell>
  )
}
