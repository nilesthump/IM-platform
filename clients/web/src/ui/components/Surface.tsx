import React,{useRef,useState} from 'react';
import type {SurfaceView} from '../../../../shared/plugin-sdk/src/host.js';
import type {Checked} from '../../../../shared/plugin-sdk/src/preflight.js';
import type {ChatSurface} from '../../application/surface.js';
import {useText} from '../i18n/context.js';

function Content({view}:{view:Extract<Checked,{kind:'declarative'}>['view']}) {
  if(view.component==='text') return <bdi className={view.tone}>{view.text}</bdi>;
  return <div className={view.direction+' gap-'+view.gap}>
    {view.children.map((item,i)=><bdi key={i} className={item.tone}>{item.text}</bdi>)}
  </div>;
}

export function Surface({chat,group,online}:{chat:ChatSurface;group:string;online:boolean}) {
  const t=useText(),region=useRef<HTMLDivElement>(null);
  const [state,setState]=useState<SurfaceView>();
  React.useLayoutEffect(()=>{
    if(!online){setState(undefined);return;}
    return chat.attach(group,region.current!,setState);
  },[chat,group,online]);

  const reason=online ? state?.reason??'checking' : 'offline';
  const label=reason==='explicit-default'?'default':
    reason==='no-selection'||reason==='authorization-changed'?'empty':
    ['declarative','custom','loading','checking','offline'].includes(reason)?reason:'failed';
  const following=!state?.explicitDefault;
  return <section className="group-surface" aria-label={t('surface.title')} data-reason={reason}
                  data-revision={state?.revision?.toString()} data-version={state?.selection?.version}>
    <div className="surface-bar">
      <strong>{t('surface.title')}</strong>
      <span role="status" className={label==='failed'?'surface-error':'muted'}>{t('surface.'+label)}</span>
      {state?.revision!==undefined&&<small>{t('surface.revision')} {state.revision.toString()}</small>}
      {online&&<button onClick={()=>void chat.preferDefault(following)}>
        {t(following?'surface.default':'surface.follow')}
      </button>}
      {label==='failed'&&<button onClick={()=>void chat.notify(group)}>{t('chat.retry')}</button>}
    </div>
    {online&&state?.checked?.kind==='declarative'&&<div className="surface-copy">
      <Content view={state.checked.view}/>
    </div>}
    <div ref={region} className="surface-region" aria-label={t('surface.custom')} hidden={reason!=='custom'}/>
  </section>;
}
