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

/** Format ISO UTC string to "YYYY. MM. DD. HH:MM" in Asia/Seoul */
export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  try { return dtFmt.format(new Date(iso)) } catch { return iso }
}

/** Format ISO UTC string to "YYYY. MM. DD." in Asia/Seoul */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  try { return dateFmt.format(new Date(iso)) } catch { return iso }
}

/** Format ISO UTC string as relative time ("3분 전", "2시간 전", etc.) */
export function formatRelative(iso: string | null | undefined): string {
  if (!iso) return '—'
  try {
    const diff = Date.now() - new Date(iso).getTime()
    const mins = Math.floor(diff / 60_000)
    if (mins < 1) return '방금'
    if (mins < 60) return `${mins}분 전`
    const hrs = Math.floor(mins / 60)
    if (hrs < 24) return `${hrs}시간 전`
    return formatDate(iso)
  } catch { return iso }
}
