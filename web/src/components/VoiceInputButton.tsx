import React, { useState } from 'react'
import { Mic, MicOff } from 'lucide-react'
import { useTranslation } from 'react-i18next'

interface VoiceInputButtonProps {
  onTranscript: (text: string) => void
  lang?: 'en-IN' | 'te-IN'
}

type SpeechRecCtor = new () => {
  lang: string
  interimResults: boolean
  maxAlternatives: number
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null
  onerror: (() => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
}

export const VoiceInputButton: React.FC<VoiceInputButtonProps> = ({
  onTranscript,
  lang = 'en-IN',
}) => {
  const { t, i18n } = useTranslation()
  const [listening, setListening] = useState(false)

  const win = window as unknown as {
    SpeechRecognition?: SpeechRecCtor
    webkitSpeechRecognition?: SpeechRecCtor
  }
  const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition

  if (!SpeechRec) {
    return (
      <button
        type="button"
        disabled
        className="btn-secondary text-xs opacity-60"
        title={t('forms.voiceUnsupported')}
      >
        <MicOff className="h-3.5 w-3.5" aria-hidden="true" />
        {t('forms.voiceUnsupported')}
      </button>
    )
  }

  const startVoice = () => {
    const rec = new SpeechRec()
    rec.lang = i18n.language === 'te' ? 'te-IN' : lang
    rec.interimResults = false
    rec.maxAlternatives = 1
    setListening(true)

    rec.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript
      if (transcript) onTranscript(transcript)
    }
    rec.onerror = () => setListening(false)
    rec.onend = () => setListening(false)
    rec.start()
  }

  return (
    <button
      type="button"
      onClick={startVoice}
      disabled={listening}
      className="btn-secondary text-xs"
      aria-label={t('forms.voiceDictate')}
    >
      <Mic className={`h-3.5 w-3.5 ${listening ? 'text-rose-600 animate-pulse' : ''}`} aria-hidden="true" />
      {listening ? t('forms.listening') : `${t('forms.voiceDictate')} (${i18n.language === 'te' ? 'te-IN' : 'en-IN'})`}
    </button>
  )
}
