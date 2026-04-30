const KR_TZ = 'Asia/Seoul'

const dtFmt = new Intl.DateTimeFormat('ko-KR', {
  timeZone: KR_TZ,
  year: 'numeric', month: '2-digit', day: '2-digit',
  hour: '2-digit', minute: '2-digit',
})
const dateFmt = new Intl.DateTimeFormat('ko-KR', {
  timeZone: KR_TZ,
  year: 'numeric', month: '2-digit', day: '2-digit',
})

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  try { return dtFmt.format(new Date(iso)) } catch { return iso }
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  try { return dateFmt.format(new Date(iso)) } catch { return iso }
}
