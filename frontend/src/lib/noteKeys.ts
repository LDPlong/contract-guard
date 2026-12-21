export type NoteFlags = Record<string,boolean>
export const noteKey = (...fields:string[]) => JSON.stringify(fields)
export function readNotes(storage:Storage|null,session:string):NoteFlags {
  try {
    const entries=JSON.parse(storage?.getItem('cg.notes.'+session) || '{}')
    return Object.fromEntries(Object.entries(entries).filter(([,v])=>typeof v==='boolean')) as NoteFlags
  } catch { return {} }
}
export function saveNotes(storage:Storage|null,session:string,flags:NoteFlags) {
  try {
    if(!storage) return false
    storage.setItem('cg.notes.'+session,JSON.stringify(flags))
    return true
  } catch { return false }
}
export function forgetDocument(flags:NoteFlags,session:string,doc:string) {
  return Object.fromEntries(Object.entries(flags).filter(([key])=>{
    try {
      const [scope,id]=JSON.parse(key)
      return scope===session && id!==doc
    } catch {return false}
  }))
}
