import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Download } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useNavigate } from 'react-router-dom'
import { z } from 'zod'
import { createAsset, downloadQrPdf, triggerDownload, type Asset } from '../api/client'

const schema = z.object({
  asset_no: z.string().min(1).max(32),
  category: z.enum(['pc', 'notebook', 'monitor', 'printer']),
  model: z.string().min(1).max(200),
  serial: z.string().max(100).optional(),
  purchased_at: z.string().optional(),
  notes: z.string().optional(),
})
type FormData = z.infer<typeof schema>

export function AssetNewPage() {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [created, setCreated] = useState<Asset | null>(null)

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<FormData>({ resolver: zodResolver(schema) })

  const createMut = useMutation({
    mutationFn: (data: FormData) =>
      createAsset({
        ...data,
        serial: data.serial || undefined,
        purchased_at: data.purchased_at || undefined,
        notes: data.notes || undefined,
      }),
    onSuccess: (asset) => {
      setCreated(asset)
      qc.invalidateQueries({ queryKey: ['assets'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })

  const pdfMut = useMutation({
    mutationFn: () => downloadQrPdf(created!.id),
    onSuccess: (blob) => triggerDownload(blob, `${created!.asset_no}.pdf`),
  })

  if (created) {
    return (
      <div className="p-6 max-w-lg">
        <div className="rounded-xl bg-white border border-gray-100 shadow-sm p-6">
          <div className="flex items-center gap-3 mb-4">
            <div className="rounded-full bg-green-100 p-2">
              <svg className="w-5 h-5 text-green-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
              </svg>
            </div>
            <div>
              <p className="font-semibold text-gray-900">자산 등록 완료</p>
              <p className="text-sm text-gray-500">{created.asset_no} — {created.model}</p>
            </div>
          </div>

          <div className="flex gap-3">
            <button
              onClick={() => pdfMut.mutate()}
              disabled={pdfMut.isPending}
              className="flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              <Download size={14} />
              QR 라벨 다운로드
            </button>
            <button
              onClick={() => navigate(`/assets/${created.id}`)}
              className="rounded-lg border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
            >
              자산 상세 보기
            </button>
            <button
              onClick={() => setCreated(null)}
              className="rounded-lg border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
            >
              추가 등록
            </button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="p-6 max-w-lg">
      <div className="flex items-center gap-3 mb-5">
        <button onClick={() => navigate('/assets')} className="text-gray-400 hover:text-gray-600">←</button>
        <h1 className="text-xl font-bold text-gray-900">새 자산 등록</h1>
      </div>

      <form
        onSubmit={handleSubmit((data) => createMut.mutate(data))}
        className="rounded-xl bg-white border border-gray-100 shadow-sm p-6 space-y-4"
      >
        <Field label="자산번호 *" error={errors.asset_no?.message}>
          <input
            {...register('asset_no')}
            placeholder="예: MS-NB-0152"
            className="input"
          />
        </Field>

        <Field label="카테고리 *" error={errors.category?.message}>
          <select {...register('category')} className="input">
            <option value="">선택</option>
            <option value="notebook">노트북</option>
            <option value="pc">PC</option>
            <option value="monitor">모니터</option>
            <option value="printer">프린터</option>
          </select>
        </Field>

        <Field label="모델명 *" error={errors.model?.message}>
          <input
            {...register('model')}
            placeholder="예: LG gram 14"
            className="input"
          />
        </Field>

        <Field label="시리얼번호" error={errors.serial?.message}>
          <input {...register('serial')} placeholder="선택 사항" className="input" />
        </Field>

        <Field label="구매일" error={errors.purchased_at?.message}>
          <input {...register('purchased_at')} type="date" className="input" />
        </Field>

        <Field label="메모" error={errors.notes?.message}>
          <textarea {...register('notes')} rows={2} className="input resize-none" />
        </Field>

        {createMut.isError && (
          <p className="text-sm text-red-600">등록에 실패했습니다. 자산번호 중복을 확인해주세요.</p>
        )}

        <button
          type="submit"
          disabled={createMut.isPending}
          className="w-full rounded-lg bg-blue-600 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {createMut.isPending ? '등록 중...' : '자산 등록'}
        </button>
      </form>

      <style>{`.input { width: 100%; border: 1px solid #e5e7eb; border-radius: 0.5rem; padding: 0.5rem 0.75rem; font-size: 0.875rem; outline: none; } .input:focus { ring: 2px solid #3b82f6; }`}</style>
    </div>
  )
}

function Field({ label, error, children }: { label: string; error?: string; children: React.ReactNode }) {
  return (
    <div>
      <label className="block text-xs font-medium text-gray-600 mb-1">{label}</label>
      {children}
      {error && <p className="mt-0.5 text-xs text-red-600">{error}</p>}
    </div>
  )
}
