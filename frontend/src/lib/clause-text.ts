/** 仅去掉已单独展示的条号，保留无标题段落和正文中的交叉引用。 */
export function clauseBody(text: string, heading: string | null): string {
  if (!heading || !/^第[一二三四五六七八九十百零〇0-9]+条$/.test(heading)) return text
  return text.startsWith(heading) ? text.slice(heading.length).trimStart() : text
}
