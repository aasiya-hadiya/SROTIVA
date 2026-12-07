import { useEffect, useId, useRef, type ReactNode } from 'react';
import { X } from 'lucide-react';

interface NativeModalProps {
  open: boolean;
  title: string;
  onClose: () => void;
  children: ReactNode;
  maxWidthClass?: string;
}

/**
 * Accessible modal built on native <dialog>.showModal().
 * Avoids redundant role="dialog", aria-modal, or manual focus traps per native dialog guidance.
 */
export function NativeModal({
  open,
  title,
  onClose,
  children,
  maxWidthClass = 'max-w-lg',
}: NativeModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open && !dialog.open) {
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onClose={() => {
        if (dialogRef.current) {
          dialogRef.current.returnValue = '';
        }
        onClose();
      }}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      className={`w-[calc(100%-2rem)] ${maxWidthClass} rounded-xl border border-slate-200 bg-white p-0 text-slate-900 shadow-xl`}
    >
      {open && (
        <div className="flex flex-col">
          <div className="flex items-center justify-between gap-4 border-b border-slate-200 px-6 py-4">
            <h1 id={titleId} className="text-lg font-semibold text-[#0f2744]">
              {title}
            </h1>
            <button
              type="button"
              onClick={onClose}
              aria-label={`Close ${title}`}
              className="inline-flex min-h-9 min-w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-800"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
          <div className="p-6">{children}</div>
        </div>
      )}
    </dialog>
  );
}

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel: string;
  confirmTone?: 'teal' | 'rose' | 'navy';
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
  children?: ReactNode;
}

const CONFIRM_BTN_STYLES: Record<NonNullable<ConfirmDialogProps['confirmTone']>, string> = {
  teal: 'bg-teal-700 hover:bg-teal-800 text-white',
  rose: 'bg-rose-700 hover:bg-rose-800 text-white',
  navy: 'bg-[#0f2744] hover:bg-[#091a30] text-white',
};

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel,
  confirmTone = 'navy',
  busy = false,
  onConfirm,
  onCancel,
  children,
}: ConfirmDialogProps) {
  return (
    <NativeModal open={open} title={title} onClose={onCancel} maxWidthClass="max-w-md">
      <p className="text-sm leading-relaxed text-slate-700">{description}</p>
      {children && <div className="mt-4">{children}</div>}
      <div className="mt-6 flex flex-wrap justify-end gap-3">
        <button
          type="button"
          autoFocus
          onClick={onCancel}
          disabled={busy}
          className="min-h-10 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          Cancel
        </button>
        <button
          type="button"
          onClick={onConfirm}
          disabled={busy}
          className={`min-h-10 rounded-lg px-4 py-2 text-sm font-semibold disabled:opacity-50 ${CONFIRM_BTN_STYLES[confirmTone]}`}
        >
          {busy ? 'Processing...' : confirmLabel}
        </button>
      </div>
    </NativeModal>
  );
}
