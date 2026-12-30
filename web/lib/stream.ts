/** Read a response of one JSON value per line as it arrives. */
export async function readLines<T>(response: Response, onLine: (value: T) => void) {
  if (!response.body) return;
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    const lines = (buffer + value).split("\n");
    buffer = lines.pop() ?? "";
    for (const line of lines) {
      if (line) onLine(JSON.parse(line) as T);
    }
  }
}
