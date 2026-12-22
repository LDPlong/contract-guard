export interface WindowBox {
  x: number
  y: number
  width: number
  height: number
}

const clamp = (value: number, min: number, max: number) =>
  Math.min(max, Math.max(min, value))

/** 在可视范围内布局，不把移动端键盘弹出后的临时尺寸写回桌面偏好。 */
export function fitWindow(view: WindowBox, preferred: WindowBox | null, expanded: boolean): WindowBox {
  const compact = view.width < 640
  const gap = compact ? 8 : 16
  const left = view.x + gap
  const top = view.y + gap
  const width = view.width - 2 * gap
  const height = view.height - 2 * gap
  if (expanded) {
    return { x: left, y: top, width, height }
  }
  const w = compact ? width : clamp(preferred?.width ?? 410, 330, width)
  const h = clamp(compact ? view.height * 0.73 : (preferred?.height ?? 600), 420, height)
  const right = left + width - w
  const bottom = top + height - h
  return {
    x: compact ? left : clamp(preferred?.x ?? right, left, right),
    y: compact ? bottom : clamp(preferred?.y ?? bottom, top, bottom),
    width: w, height: h,
  }
}

/** 左上角拖动缩放时，固定右下角，避免碰到最小尺寸后整个窗口跟着移动。 */
export function resizeWindow(box: WindowBox, view: WindowBox, dx: number, dy: number): WindowBox {
  const right = box.x + box.width
  const bottom = box.y + box.height
  const x = clamp(box.x + dx, view.x + 16, right - Math.min(330, box.width))
  const y = clamp(box.y + dy, view.y + 16, bottom - Math.min(420, box.height))
  return { x, y, width: right - x, height: bottom - y }
}
