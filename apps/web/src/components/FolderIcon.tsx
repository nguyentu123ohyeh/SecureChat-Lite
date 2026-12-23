import { Bookmark, Briefcase, Folder, Star, UsersRound } from 'lucide-react'
import type { FolderIconName } from '../services/organization'

export const folderIconLabels: Record<FolderIconName, string> = {
  folder: 'Thư mục', star: 'Ngôi sao', briefcase: 'Công việc', people: 'Nhóm', bookmark: 'Dấu trang',
}
const icons = { folder: Folder, star: Star, briefcase: Briefcase, people: UsersRound, bookmark: Bookmark }

export function FolderIcon({ name, size = 18 }: { name?: FolderIconName; size?: number }) {
  const Icon = name ? icons[name] ?? Folder : Folder
  return <Icon size={size} aria-hidden="true" />
}
