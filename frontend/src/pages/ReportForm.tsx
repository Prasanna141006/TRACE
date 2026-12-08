import { ArrowLeft, Camera, MapPin, Upload, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ReportError, ReportLoading } from '../components/ReportFeedback'
import { useAuth } from '../hooks/useAuth'
import { useObjectUrl } from '../hooks/useObjectUrl'
import { useReportData } from '../hooks/useReportData'
import { api, submitReport } from '../services/api'
import { getRequestToken } from '../services/requestToken'
import type { ReportInput, ReportKind, ReportingOptions } from '../types/reporting'

const PHOTO_TYPES = ['image/jpeg', 'image/png', 'image/webp']

export function ReportForm({ kind }: { kind: ReportKind }) {
  const { result, retry } = useReportData(api.reportOptions)
  const title = kind === 'lost' ? 'Report a lost item' : 'Report a found item'

  return (
    <div className="max-w-4xl">
      <Link className="report-back" to="/"><ArrowLeft size={16} aria-hidden="true" /> Overview</Link>
      <header className="mt-4 mb-7">
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">{title}</h1>
        <p className="mt-2 text-muted">{kind === 'lost'
          ? 'Describe what you lost and where you last remember having it.'
          : 'Describe the item and where you found it.'}</p>
      </header>
      {result.status === 'loading' && <ReportLoading>Loading reporting options…</ReportLoading>}
      {result.status === 'error' && <ReportError message={result.message} retry={retry} />}
      {result.status === 'ready' && <ReportFields key={kind} kind={kind} options={result.data} />}
    </div>
  )
}

function ReportFields({ kind, options }: { kind: ReportKind; options: ReportingOptions }) {
  const auth = useAuth()
  const navigate = useNavigate()
  const [level, setLevel] = useState('')
  const [photo, setPhoto] = useState<File | null>(null)
  const [photoError, setPhotoError] = useState('')
  const [submitError, setSubmitError] = useState('')
  const [progress, setProgress] = useState<number | null>(null)
  const [busy, setBusy] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)
  const inFlight = useRef<AbortController | null>(null)
  const submissionId = useRef<string | null>(null)
  const preview = useObjectUrl(photo)
  const zones = options.levels.find((option) => option.id === level)?.zones ?? []
  const stationNow = new Date(Date.now() + 330 * 60_000).toISOString().slice(0, 16)

  useEffect(() => () => inFlight.current?.abort(), [])

  function selectPhoto(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] ?? null
    setPhotoError('')
    if (file && (!PHOTO_TYPES.includes(file.type) || file.size > options.max_photo_bytes || !file.size)) {
      setPhoto(null)
      setPhotoError('Choose a JPEG, PNG, or WebP image up to 8 MB.')
      event.target.value = ''
      return
    }
    setPhoto(file)
  }

  function removePhoto() {
    setPhoto(null)
    setPhotoError('')
    submissionId.current = null
    if (fileInput.current) fileInput.current.value = ''
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (inFlight.current || auth.status !== 'ready' || !auth.user) return
    const fields = new FormData(event.currentTarget)
    const field = (name: string) => String(fields.get(name) ?? '').trim()
    const occurredAt = new Date(`${field('occurred_at')}+05:30`)
    const payload: ReportInput = {
      kind, title: field('title'), category: field('category'), description: field('description'),
      colour: field('colour'), brand: field('brand'), distinctive_features: field('distinctive_features'),
      notes: field('notes'), occurred_at: '',
      location: { station_id: options.station.id, level, zone: field('zone') },
    }

    setSubmitError('')
    if (!payload.title || !payload.colour || !payload.description) {
      setSubmitError('Enter an item name, colour, and description.')
      return
    }
    if (!Number.isFinite(occurredAt.getTime()) || occurredAt.getTime() > Date.now() + 300_000) {
      setSubmitError('Choose an approximate date and time in the past.')
      return
    }
    if (photoError) {
      setSubmitError('Choose a valid photo or remove the attachment before submitting.')
      return
    }
    payload.occurred_at = occurredAt.toISOString()
    const abort = new AbortController()
    inFlight.current = abort
    submissionId.current ??= crypto.randomUUID()
    setBusy(true)
    setProgress(photo ? 0 : null)
    try {
      const token = await getRequestToken(auth.user, abort.signal)
      const report = await submitReport(payload, photo, submissionId.current, token, abort.signal, setProgress)
      await navigate(`/reports/${report.id}`, { replace: true, state: { submitted: true } })
    } catch (error) {
      if (!abort.signal.aborted) {
        setSubmitError(error instanceof Error ? error.message : 'Your report could not be saved. Try again.')
      }
    } finally {
      inFlight.current = null
      if (!abort.signal.aborted) {
        setBusy(false)
        setProgress(null)
      }
    }
  }

  return (
    <form className="space-y-5" onSubmit={save} onChange={() => { submissionId.current = null }}>
      <fieldset disabled={busy} className="space-y-5">
        <section className="panel space-y-5" aria-labelledby="item-heading">
          <h2 id="item-heading" className="text-lg font-semibold">Item details</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="report-field">Item name
              <input name="title" required maxLength={120} placeholder={kind === 'lost' ? 'e.g. Wireless earbuds' : 'e.g. Canvas backpack'} />
            </label>
            <label className="report-field">Category
              <select name="category" required defaultValue="">
                <option value="" disabled>Choose a category</option>
                {options.categories.map((option) => <option key={option.id} value={option.id}>{option.label}</option>)}
              </select>
            </label>
            <label className="report-field">Colour<input name="colour" required maxLength={80} /></label>
            <label className="report-field"><span>Brand <span className="text-muted">(optional)</span></span>
              <input name="brand" maxLength={100} />
            </label>
          </div>
          <label className="report-field">Description
            <textarea name="description" rows={3} required maxLength={1500} />
          </label>
          <label className="report-field">Distinctive features
            <textarea name="distinctive_features" rows={2} maxLength={1000} placeholder="Stickers, marks, damage, or other details that help identify it" />
          </label>
        </section>

        <section className="panel space-y-5" aria-labelledby="location-heading">
          <h2 id="location-heading" className="flex items-center gap-2 text-lg font-semibold">
            <MapPin size={19} className="text-accent" aria-hidden="true" /> {kind === 'lost' ? 'Last known location' : 'Found location'}
          </h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="report-field">Station<input readOnly value={options.station.label} /></label>
            <label className="report-field">Approximate date and time ({kind === 'lost' ? 'lost' : 'found'}, IST)
              <input name="occurred_at" type="datetime-local" required max={stationNow} />
            </label>
            <label className="report-field">Level
              <select value={level} required onChange={(event) => setLevel(event.target.value)}>
                <option value="" disabled>Choose a level</option>
                {options.levels.map((option) => <option key={option.id} value={option.id}>{option.label}</option>)}
              </select>
            </label>
            <label className="report-field">Location zone
              <select key={level} name="zone" defaultValue="" required disabled={!level}>
                <option value="" disabled>{level ? 'Choose a zone' : 'Choose a level first'}</option>
                {zones.map((zone) => <option key={zone.id} value={zone.id}>{zone.label}</option>)}
              </select>
            </label>
          </div>
          <label className="report-field">Additional notes
            <textarea name="notes" rows={2} maxLength={1000} />
          </label>
        </section>

        <section className="panel" aria-labelledby="photo-heading">
          <h2 id="photo-heading" className="flex items-center gap-2 text-lg font-semibold">
            <Camera size={19} className="text-accent" aria-hidden="true" /> Photograph
          </h2>
          {options.photo_upload_enabled ? (
            <>
              <p className="mt-2 text-sm text-muted">Optional. Use a JPEG, PNG, or WebP image up to 8 MB.</p>
              <label className="report-field mt-4">
                <span>Choose a photo</span>
                <input ref={fileInput} className="py-2" type="file" accept={PHOTO_TYPES.join(',')} onChange={selectPhoto} />
              </label>
              {preview && (
                <div className="mt-4 flex flex-wrap items-start gap-3">
                  <img className="max-h-52 max-w-full rounded-lg border border-line object-contain" src={preview} alt="Selected photo preview" />
                  <button className="action" type="button" onClick={removePhoto}><X size={16} aria-hidden="true" /> Remove photo</button>
                </div>
              )}
              {photoError && (
                <div className="mt-3">
                  <ReportError message={photoError} />
                  <button type="button" className="action mt-2" onClick={removePhoto}>Clear photo selection</button>
                </div>
              )}
            </>
          ) : (
            <p className="mt-2 text-sm text-muted">Photo uploads are unavailable. You can submit this report without a photo.</p>
          )}
        </section>
      </fieldset>

      {submitError && <ReportError message={submitError} />}
      {busy && progress !== null && (
        <div className="grid gap-2">
          <p role="status" className="text-sm text-muted">{progress < 100 ? `Uploading photo… ${progress}%` : 'Saving report…'}</p>
          <progress className="w-full accent-accent" value={progress} max={100} aria-label="Photo upload progress" />
        </div>
      )}
      {busy && progress === null && <ReportLoading>Saving report…</ReportLoading>}
      <div className="flex flex-wrap gap-3">
        <button className="report-primary" type="submit" disabled={busy}>
          <Upload size={17} aria-hidden="true" /> Submit report
        </button>
        <Link className="action" to="/">{busy ? 'Back to overview' : 'Cancel'}</Link>
      </div>
    </form>
  )
}
