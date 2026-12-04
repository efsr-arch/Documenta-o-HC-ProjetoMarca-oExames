const recife = { timeZone: 'America/Recife' };
const localDate = new Intl.DateTimeFormat('pt-BR', { ...recife, dateStyle: 'short' });
const localTime = new Intl.DateTimeFormat('pt-BR', { ...recife, timeStyle: 'short', hourCycle: 'h23' });

export function formatExamSlot(iso: string): { date: string; time: string } {
  const timestamp = new Date(iso);
  return { date: localDate.format(timestamp), time: localTime.format(timestamp) };
}

export interface PreparationText {
  instructions: string;
  recommendations?: string | null;
}

export function preparationInstructions(preparation: PreparationText): string {
  return [preparation.instructions, preparation.recommendations].filter(Boolean).join('\n\n');
}

export function preparationMessage(exam: string, startsAt: string, place: string, preparation: PreparationText): string {
  const { date, time } = formatExamSlot(startsAt);
  const details = [exam, `Data: ${date}`, `Horário: ${time}`];
  if (place) details.push(`Local: ${place}`);
  return details.join('\n') + '\n\n' + preparationInstructions(preparation);
}

export async function copyOperationalText(value: string, clipboard: Pick<Clipboard, 'writeText'> = navigator.clipboard): Promise<void> {
  if (!value.trim() || !clipboard) {
    throw new Error('Texto ou área de transferência indisponível.');
  }
  await clipboard.writeText(value);
}
