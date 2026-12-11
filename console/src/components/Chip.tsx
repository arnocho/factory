import { asksYou, type Ticket } from '../model/flow';

const SAYS: Record<Ticket['state'], [className: string, text: string]> = {
  running: ['chip run', 'running'],
  waiting: ['chip', 'waiting'],
  queued: ['chip outline', 'queued'],
  failed: ['chip bad', 'failed'],
  stopped: ['chip bad', 'stopped'],
  done: ['chip', 'closed'],
  resting: ['chip', 'closed'],
};

/** One word on where a ticket stands. A merged change and a question for a person come before the run's own state. */
export function StateChip({ ticket, large }: { ticket: Ticket; large?: boolean }) {
  // A state this version does not know is shown as Archon names it.
  let [className, text] = (SAYS as Record<string, [string, string] | undefined>)[ticket.state] ?? ['chip', String(ticket.state)];
  if (asksYou(ticket)) [className, text] = ['chip wait', 'waiting on you'];
  else if (ticket.column === 'merged') [className, text] = ['chip ok', 'merged'];
  return <span className={large ? `${className} lg` : className}>{text}</span>;
}
