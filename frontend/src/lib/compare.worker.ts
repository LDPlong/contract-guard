import { compareClauses } from './compare'
self.onmessage = ({data}) => self.postMessage(compareClauses(data[0], data[1]))
