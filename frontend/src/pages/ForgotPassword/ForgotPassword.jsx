import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
<<<<<<< HEAD
import { MailCheck, Loader2, ArrowLeft, CheckCircle2 } from 'lucide-react'
import AuthShell from '../../components/layout/AuthShell'
import { Field, Input, PasswordInput } from '../../components/common/Field'
import { authService } from '../../services/authService'
import { errorMessage } from '../../services/apiClient'
import { passwordStrength } from '../../utils/password'
=======
import { MailCheck, Loader2, ArrowLeft } from 'lucide-react'
import AuthShell from '../../components/layout/AuthShell'
import SimulatedBadge from '../../components/common/SimulatedBadge'
import { Field, Input } from '../../components/common/Field'
import { authService } from '../../services/authService'
import { errorMessage } from '../../services/apiClient'
>>>>>>> origin/main

const schema = z.object({
  businessId: z.string().trim().regex(/^FAI-[A-Za-z0-9]{6}$/, 'Business ID looks like FAI-7K2M9Q'),
  email: z.string().email('Enter a valid email'),
})

export default function ForgotPassword() {
<<<<<<< HEAD
  const [account, setAccount] = useState(null), [code, setCode] = useState(''), [ticket, setTicket] = useState('')
  const [password, setPassword] = useState(''), [confirm, setConfirm] = useState(''), [err, setErr] = useState('')
  const [busy, setBusy] = useState(false), [done, setDone] = useState(false)
  const { register, handleSubmit, formState: { errors } } = useForm({ resolver: zodResolver(schema) })
  const strength = passwordStrength(password)

  const sendCode = async (values) => {
    setErr(''); setBusy(true)
    try {
      await authService.sendEmailCode({ ...values, purpose: 'password_reset' })
      setAccount({ businessId: values.businessId.trim().toUpperCase(), email: values.email.trim().toLowerCase() })
    } catch (e) { setErr(errorMessage(e)) }
    finally { setBusy(false) }
  }

  const verifyCode = async (e) => {
    e.preventDefault(); setErr('')
    if (!/^\d{6}$/.test(code)) { setErr('Enter the 6-digit code from your email.'); return }
    setBusy(true)
    try {
      const result = await authService.verifyEmailCode({ ...account, purpose: 'password_reset', code })
      setTicket(result.verificationToken)
    } catch (e2) { setErr(errorMessage(e2)) }
    finally { setBusy(false) }
  }

  const resendCode = async () => {
    setErr(''); setBusy(true)
    try { await authService.sendEmailCode({ ...account, purpose: 'password_reset' }); setCode('') }
    catch (e) { setErr(errorMessage(e)) }
    finally { setBusy(false) }
  }

  const resetPassword = async (e) => {
    e.preventDefault(); setErr('')
    if (password.length < 8 || !/[a-z]/.test(password) || !/[A-Z]/.test(password) || !/\d/.test(password) || !/[^A-Za-z0-9]/.test(password)) {
      setErr('Use at least 8 characters with upper and lower case letters, a number, and a symbol.'); return
    }
    if (password !== confirm) { setErr('Passwords do not match.'); return }
    setBusy(true)
    try { await authService.completePasswordReset({ ...account, verificationToken: ticket, newPassword: password }); setDone(true) }
    catch (e2) { setErr(errorMessage(e2)) }
    finally { setBusy(false) }
  }

  return (
    <AuthShell title="Reset your password" subtitle="Verify your email, then choose a new password.">
      {done ? <div className="card p-6 text-center"><CheckCircle2 className="mx-auto text-success" size={38} /><p className="mt-4 font-semibold">Password changed</p><p className="mt-1 text-sm text-muted">Your password has been updated. Sign in with the new password.</p><Link to="/login" className="btn-primary mt-5 w-full">Continue to login</Link></div>
        : !account ? <form onSubmit={handleSubmit(sendCode)} className="space-y-5" noValidate>
          <Field label="Business ID" error={errors.businessId?.message}><Input placeholder="FAI-7K2M9Q" className="uppercase" error={errors.businessId} {...register('businessId')} /></Field>
          <Field label="Account email" error={errors.email?.message}><Input type="email" placeholder="you@gmail.com" error={errors.email} {...register('email')} /></Field>
          {err && <p role="alert" className="rounded-xl bg-danger/10 px-3.5 py-2.5 text-sm text-danger">{err}</p>}
          <button className="btn-primary w-full" disabled={busy}>{busy ? <><Loader2 size={16} className="animate-spin" />Sending code…</> : 'Send verification code'}</button>
        </form>
        : !ticket ? <form onSubmit={verifyCode} className="space-y-5" noValidate>
          <div className="rounded-xl bg-primary/5 p-4 text-sm"><MailCheck className="mb-2 text-primary" size={20} /><p>If the account details match, a code has been sent to <strong>{account.email}</strong>. It expires in 10 minutes.</p></div>
          <Field label="6-digit verification code"><Input inputMode="numeric" autoComplete="one-time-code" maxLength={6} placeholder="000000" value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))} /></Field>
          {err && <p role="alert" className="rounded-xl bg-danger/10 px-3.5 py-2.5 text-sm text-danger">{err}</p>}
          <button className="btn-primary w-full" disabled={busy}>{busy ? <><Loader2 size={16} className="animate-spin" />Checking code…</> : 'Verify code'}</button>
          <button type="button" className="btn-ghost w-full" disabled={busy} onClick={resendCode}>Resend code</button>
          <button type="button" className="btn-ghost w-full" disabled={busy} onClick={() => { setAccount(null); setCode(''); setErr('') }}>Use a different email</button>
        </form>
        : <form onSubmit={resetPassword} className="space-y-5" noValidate>
          <p className="rounded-xl bg-success/10 px-4 py-3 text-sm text-success">Email verified. Choose a new password.</p>
          <Field label="New password"><PasswordInput autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
          {password && <div aria-live="polite"><div className="flex gap-1.5">{[1, 2, 3, 4].map((n) => <span key={n} className={`h-1.5 flex-1 rounded-full ${n <= strength.score ? strength.color : 'bg-line'}`} />)}</div><p className="mt-1.5 text-xs text-muted">Strength: <span className="font-medium text-ink">{strength.label}</span></p></div>}
          <Field label="Confirm new password"><PasswordInput autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} /></Field>
          {err && <p role="alert" className="rounded-xl bg-danger/10 px-3.5 py-2.5 text-sm text-danger">{err}</p>}
          <button className="btn-primary w-full" disabled={busy}>{busy ? <><Loader2 size={16} className="animate-spin" />Updating password…</> : 'Change password'}</button>
        </form>}
=======
  const [sentTo, setSentTo] = useState(null)
  const [err, setErr] = useState('')
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm({ resolver: zodResolver(schema) })
  const onSubmit = async (v) => {
    setErr('')
    try { await authService.forgotPassword(v); setSentTo(v.email) } catch (e) { setErr(errorMessage(e)) }
  }
  return (
    <AuthShell title="Reset your password" subtitle="Enter your Business ID and email. We’ll send a reset link.">
      {sentTo ? (
        <div className="card p-6 text-center">
          <MailCheck className="mx-auto text-success" size={36} />
          <p className="mt-4 font-semibold">Check your inbox</p>
          <p className="mt-1 text-sm text-muted">If an account exists for {sentTo}, a reset link is on its way.</p>
          <div className="mt-4"><SimulatedBadge>Simulated: no email is actually sent.</SimulatedBadge></div>
        </div>
      ) : (
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
          <Field label="Business ID" error={errors.businessId?.message}><Input placeholder="FAI-7K2M9Q" className="uppercase" error={errors.businessId} {...register('businessId')} /></Field>
          <Field label="Email" error={errors.email?.message}><Input type="email" placeholder="you@business.com" error={errors.email} {...register('email')} /></Field>
          {err && <p role="alert" className="rounded-xl bg-danger/10 px-3.5 py-2.5 text-sm text-danger">{err}</p>}
          <button className="btn-primary w-full" disabled={isSubmitting}>{isSubmitting ? <><Loader2 size={16} className="animate-spin" />Sending…</> : 'Send reset link'}</button>
        </form>
      )}
>>>>>>> origin/main
      <Link to="/login" className="mt-6 inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline"><ArrowLeft size={14} />Back to login</Link>
    </AuthShell>
  )
}
