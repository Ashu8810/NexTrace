import { useCallback, useEffect, useRef } from 'react'
import { X } from 'lucide-react'
import { getEvidence } from '../../api/accountIntelligence'
import { useAccountIntelligence } from '../../hooks/useAccountIntelligence'
import { timestamp } from '../../lib/accountFormat'
import { Resource, Empty } from './Shared'
import { EvidenceDetail } from './EvidenceSection'

export function EvidenceInspector({
  companyId,
  asOf,
  evidenceId,
  onClose,
}: {
  companyId: string
  asOf: string
  evidenceId: number | string
  onClose: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const load = useCallback(
    (signal: AbortSignal) =>
      getEvidence(companyId, { as_of: asOf, evidence_id: evidenceId }, signal),
    [companyId, asOf, evidenceId],
  )
  const result = useAccountIntelligence(
    `${companyId}:${asOf}:${evidenceId}`,
    true,
    load,
  )
  useEffect(() => {
    const element = dialog.current
    const previous =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null
    const overflow = document.body.style.overflow
    element?.showModal()
    document.body.style.overflow = 'hidden'
    return () => {
      element?.close()
      document.body.style.overflow = overflow
      if (previous?.isConnected) previous.focus()
    }
  }, [])
  return (
    <dialog
      ref={dialog}
      className="evidence-inspector"
      aria-labelledby="evidence-inspector-title"
      onKeyDown={(event) => {
        if (event.key !== 'Tab') return
        const focusable = [
          ...event.currentTarget.querySelectorAll<HTMLElement>(
            'button:not([disabled]), a[href], input, select, textarea, [tabindex="0"]',
          ),
        ].filter((element) => element.getClientRects().length)
        const first = focusable[0]
        const last = focusable[focusable.length - 1]
        if (
          event.shiftKey &&
          (document.activeElement === first ||
            document.activeElement === event.currentTarget)
        ) {
          event.preventDefault()
          last?.focus()
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault()
          first?.focus()
        }
      }}
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
    >
      <div className="inspector-heading">
        <div>
          <div className="eyebrow">ACCOUNT PROVENANCE</div>
          <h2 id="evidence-inspector-title">Evidence #{evidenceId}</h2>
        </div>
        <button
          autoFocus
          className="button secondary"
          aria-label="Close evidence inspector"
          onClick={onClose}
        >
          <X size={18} />
        </button>
      </div>
      <p className="inspector-reference">
        Account #{companyId} · {timestamp(asOf)}
      </p>
      <Resource result={result}>
        {(data) =>
          data.evidence.items.length ? (
            data.evidence.items.map((item) => (
              <EvidenceDetail key={item.id} item={item} />
            ))
          ) : (
            <Empty name="evidence in this account context" />
          )
        }
      </Resource>
    </dialog>
  )
}
