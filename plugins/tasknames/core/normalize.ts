// LF normalisation and BOM strip: the text every hash and every parse sees.

export const normalizeText = (raw: string): string => {
  const noBom = raw.charCodeAt(0) === 0xfeff ? raw.slice(1) : raw
  return noBom.replace(/\r\n?/g, '\n')
}
