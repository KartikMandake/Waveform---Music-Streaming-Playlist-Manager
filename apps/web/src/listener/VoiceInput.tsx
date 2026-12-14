import { useEffect, useRef, useState } from 'react';
import { Mic, Square, X } from 'lucide-react';
import { BrowserSTTProvider } from './speech';

export default function VoiceInput({ onTranscript }: { onTranscript: (text: string, duration: number) => void }) {
  const provider = useRef(new BrowserSTTProvider());
  const dialog = useRef<HTMLDialogElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>();
  const [listening, setListening] = useState(false);
  const [message, setMessage] = useState('');
  const [consent, setConsent] = useState(false);
  useEffect(() => { const speech = provider.current; return () => { speech.stop(); clearTimeout(timer.current); }; }, []);
  function stop() { provider.current.stop(); clearTimeout(timer.current); setListening(false); }
  function start() {
    dialog.current?.close(); setMessage(''); setListening(true);
    provider.current.start((text, duration) => { onTranscript(text, duration); setMessage('Your words are ready. Review them, then choose Play Waveform.'); }, setMessage, () => { setListening(false); clearTimeout(timer.current); });
    timer.current = setTimeout(stop, 15000);
  }
  return <>
    <button className={`voice-button ${listening ? 'listening' : ''}`} aria-label={listening ? 'Stop listening' : 'Describe mood with voice'} type='button' onClick={() => {
      if (listening) { stop(); return; }
      if (!provider.current.available()) { setMessage('Voice is unavailable in this browser. You can type your mood instead.'); return; }
      setConsent(false); dialog.current?.showModal();
    }}>{listening ? <Square size={17} /> : <Mic size={19} />}</button>
    <dialog ref={dialog} className='wave-dialog' aria-label='Voice input consent'><div className='section-heading'><h2>Say what’s on your mind.</h2><button aria-label='Close voice consent' type='button' onClick={() => dialog.current?.close()}><X size={20} /></button></div><p className='muted'>Your browser handles speech recognition and may send microphone audio to its speech provider. Waveform does not upload or store raw microphone audio. You can always type instead.</p><label className='consent'><input type='checkbox' checked={consent} onChange={event => setConsent(event.target.checked)} />I agree to use my browser’s speech service.</label><button type='button' className='primary voice-start' disabled={!consent} onClick={start}>Start listening</button></dialog>
    {(listening || message) && <p className='voice-status' role='status'>{listening ? 'Listening… tap stop when you’re done.' : message}</p>}
  </>;
}
