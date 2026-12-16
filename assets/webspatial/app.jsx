import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {SpatialBoot} from '@webspatial/react-sdk';

const zh = /^zh/i.test(navigator.language);
document.documentElement.lang = zh ? 'zh-CN' : 'en';
const t = (en, cn) => zh ? cn : en;
const minute = 60000;
const pad = n => String(n).padStart(2,'0');

function countdown(duration) {
  const wallEnd = Date.now() + duration;
  let end = performance.now() + duration;
  return {
    read() {
      const now = performance.now();
      // Keep time spent asleep even if the wall clock is later moved back.
      end = Math.min(end, now + (wallEnd - Date.now()));
      return Math.max(0, end - now);
    }
  };
}

function Watch({flat}) {
  const [length, setLength] = useState(15);
  const [left, setLeft] = useState(length*minute);
  const [timer, setTimer] = useState(null);
  const running = timer !== null;
  const complete = left === 0;

  function setDuration(n) {
    setTimer(null);
    setLength(n);
    setLeft(n*minute);
  }
  function toggle() {
    if (running) {
      setLeft(timer.read());
      setTimer(null);
    } else {
      const remain = left || length*minute;
      setLeft(remain);
      setTimer(countdown(remain));
    }
  }

  useEffect(() => {
    if (!timer) return;
    const sync = () => {
      // Reconcile after a hidden or frozen window. Never count interval callbacks.
      const remaining = timer.read();
      setLeft(remaining);
      if (remaining === 0) setTimer(null);
    };
    const id = setInterval(sync, 250);
    document.addEventListener('visibilitychange',sync);
    window.addEventListener('pageshow',sync);
    return () => {
      clearInterval(id);
      document.removeEventListener('visibilitychange',sync);
      window.removeEventListener('pageshow',sync);
    };
  },[timer]);

  const remaining = Math.ceil(left/1000);
  const time = pad(Math.floor(remaining/60))+':'+pad(remaining%60);
  const status = complete ? t('Take a break','休息一下') : running ? t('Focusing','专注中')
    : left===length*minute ? t('Ready to focus','准备专注') : t('Paused','已暂停');
  const action = running ? t('Pause','暂停') : complete ? t('Start again','再来一次')
    : left===length*minute ? t('Start','开始') : t('Resume','继续');

  return <main>
    <h1><img src="./icon-512.png" alt="" />Tide Desk</h1>
    <section enable-xr={!flat} className="watch" aria-label={t('Focus timer','专注计时器')}>
      <svg viewBox="0 0 300 300" aria-hidden="true">
        <circle cx="150" cy="150" r="139" stroke="#34757a" strokeWidth="5" fill="none"/>
        <circle cx="150" cy="150" r="139" fill="none" stroke="#ffcd68" strokeWidth="6" strokeLinecap="round"
                transform="rotate(-90 150 150)" pathLength="100" strokeDasharray="100"
                strokeDashoffset={100*(1-left/(length*minute))}/>
        {Array.from({length:60},(_,i) => <path key={i} d={i%5 ? 'M150 22v3' : 'M150 21v8'}
          transform={'rotate('+i*6+' 150 150)'} stroke={i%5?'#649693':'#cef4db'} strokeWidth="1.8"/>)}
        <circle cx="150" cy="75" r="15" fill="#ffcd68"/>
        <path fill="#104850" d="M115 77h70v17h-70z"/>
        <path stroke="#9de6c9" fill="none" strokeWidth="3" strokeLinecap="round"
              d="M124 80q13-5 26 0t26 0M132 88q10-4 18 0t18 0"/>
      </svg>
      <output role="timer" aria-live="off">{time}</output>
      <span role="status">{status}</span>
    </section>
    <div className="times" aria-label={t('Duration in minutes','分钟数')} role="group">
      {[5,15,25].map(n => <button key={n} aria-pressed={length===n} disabled={running}
        onClick={()=>setDuration(n)}>{n}{t(' min',' 分钟')}</button>)}
    </div>
    <div className="actions" enable-xr={!flat}>
      <button className="primary" onClick={toggle}>{action}</button>
      <button onClick={()=>setDuration(length)}>{t('Reset','重置')}</button>
    </div>
    {flat && <small>{t('Standard view','平面模式')}</small>}
  </main>;
}

function App() {
  const [failed,setFailed] = useState(false);
  const [ready,setReady] = useState(false);
  const [flat,setFlat] = useState(new URLSearchParams(location.search).has('flat'));
  if (flat) return <Watch flat/>;
  return <>
    {(!ready || failed) && <aside>
      <p role="status">{failed ? t('The spatial view could not start.','空间视图启动失败。')
                               : t('Opening Tide Desk…','正在打开专注潮汐…')}</p>
      <button onClick={()=>setFlat(true)}>{t('Use standard view','使用平面模式')}</button>
    </aside>}
    {!failed && <SpatialBoot onReady={()=>setReady(true)} onError={()=>setFailed(true)}>
      <Watch flat={false}/>
    </SpatialBoot>}
  </>;
}
createRoot(document.getElementById('root')).render(<App/>);
