export type Theme = 'dark' | 'light'
export type Tab = 'bids' | 'successful' | 'favorites' | 'admin'
export type User = {
  id: number
  username: string
  displayName: string | null
  role: string
  createdAt: string | null
}
export const isAdmin = (u: User | null | undefined) =>
  u?.role === 'admin' || u?.username === 'admin'
export interface Settings {
  userId: number
  defaultBsnsDiv: string
  defaultStatus: string
  defaultSort: string
  defaultUseKeywords: boolean
  defaultDateRange: number
  theme: Theme
  telegramChatId: string
  telegramEnabled: boolean
  telegramGroupId: number | null
}
export interface Group {
  id: number
  userId: number
  groupName: string
  isActive: boolean
  keywordCount: number
}
export interface Keyword {
  id: number
  userId: number
  groupId: number
  keyword: string
  keywordType: 'include' | 'exclude'
  category: string | null
  isActive: boolean
}
export type Keywords = Record<'include' | 'exclude', Keyword[]>
export interface Summary {
  totalBids: number
  activeBids: number
  closingBids: number
  todayBids: number
  lastSyncAt: string | null
}
export interface Notice {
  id: number
  bidNtceNo: string
  bidNtceOrd: string | null
  bidNtceNm: string | null
  bsnsDivNm: string | null
  ntceInsttNm: string | null
  opengDate: string | null
  opengTm: string | null
  bidNtceUrl: string | null
}
export interface Bid extends Notice {
  bidNtceSttusNm: string | null
  bidNtceDate: string | null
  bidNtceBgn: string | null
  bidBeginDate: string | null
  bidBeginTm: string | null
  bidClseDate: string | null
  bidClseTm: string | null
  asignBdgtAmt: number | null
  presmptPrce: number | null
  ntceInsttOfclNm: string | null
  ntceInsttOfclTel: string | null
  ntceInsttOfclEmail: string | null
  dmndInsttNm: string | null
  ntceInsttCd: string | null
  dmndInsttCd: string | null
  intrntnlBidYn: string | null
  elctrnBidYn: string | null
  cntrctCnclsSttusNm: string | null
  cntrctCnclsMthdNm: string | null
  bidwinrDcsnMthdNm: string | null
  createdAt: string | null
}
export interface Award extends Notice {
  sucsfbidCmpnyNm: string | null
  sucsfbidAmt: number | null
  sucsfbidRate: number | null
  failReason: string | null
  prtcptCnum: number | null
}
export interface Page<T> {
  items: T[]
  total: number
  page: number
  per_page: number
  pages: number
}
export interface BidsPage extends Page<Bid> {
  activeBids: number
  closingBids: number
  todayBids: number
  fetchedAt: string
}
export interface Participant {
  id: number
  bidNtceNo: string
  rank: number | null
  bsnsNo: string | null
  cmpnyNm: string | null
  ceoNm: string | null
  bidAmt: number | null
  bidRate: number | null
  sucsfYn: string | null
  note: string | null
}
export interface Watchlist {
  favorites: { id: number; bidNtceNo: string; bidInfo: Partial<Bid>; createdAt: string | null }[]
  bidNtceNos: string[]
}
export interface Job {
  id: number
  jobType: string
  status: string
  paramsJson: Record<string, unknown>
  progressJson: Record<string, unknown>
  cancelRequested: boolean
  errorMessage: string | null
  createdBy: number | null
  startedAt: string | null
  finishedAt: string | null
  createdAt: string
}
export interface Stats extends Summary {
  totalUsers: number
  totalSuccessful: number
  totalParticipations: number
  todaySuccessful: number
  workerHeartbeat: string | null
  latestJob: Job | null
}
