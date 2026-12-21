import {Poll} from './Poll.js';
import React,{useRef,useState} from 'react';
import {useText} from '../i18n/context.js';
import type {SurfaceView} from '../../../../shared/plugin-sdk/src/host.js';
import type {DesktopSurface} from '../../application/ui/surface.js';

export function Surface({chat,group,online}:{chat:DesktopSurface;group:string;online:boolean}) {
  const slot=useRef<HTMLDivElement>(null);
  const [state,setState]=useState<SurfaceView>();
  const t=useText();
  React.useLayoutEffect(()=>{
    if(!online){setState(undefined);return;}
    return chat.attach(group,slot.current!,setState);
  },[chat,group,online]);
  const reason=online?state?.reason??'checking':'offline';
  const label=reason==='explicit-default'?'default':
    reason==='no-selection'||reason==='authorization-changed'?'empty':
    ['declarative','custom','loading','checking','offline'].includes(reason)?reason:'failed';
  const view=online&&state?.checked?.kind==='declarative'?state.checked.view:undefined;
  const message=online&&state?.messageId;
  const title=t(message?'poll.title':'surface.title');
  return <section className="group-surface" aria-label={title} data-reason={reason} data-slot={message?'message_renderer':'conversation_surface'}
                  data-revision={state?.revision?.toString()} data-version={state?.selection?.version}>
    <div className="surface-bar">
      <strong>{title}</strong>
      <span role="status" className={label==='failed'?'surface-error':''}>{t('surface.'+label)}
        {label==='failed'&&<bdi> · {reason}</bdi>}
      </span>
      {state?.revision!==undefined&&<span>{t('surface.revision')} {state.revision.toString()}</span>}
      {state?.selection&&<span>v{state.selection.version}</span>}
      {message&&<button onClick={()=>void chat.controls.dismissPoll()}>{t('poll.close')}</button>}
      {online&&!message&&<button onClick={()=>void chat.preferDefault(!state?.explicitDefault)}>
        {t(state?.explicitDefault?'surface.follow':'surface.default')}
      </button>}
      {label==='failed'&&<button onClick={()=>void chat.notify(group)}>{t('chat.retry')}</button>}
    </div>
    {view&&<div className={'surface-copy '+(view.component==='stack'?view.direction+' gap-'+view.gap:'')}>
      {(view.component==='stack'?view.children:[view]).map((item,i)=><bdi className={item.tone} key={i}>{item.text}</bdi>)}
    </div>}
    <div ref={slot} className="surface-region" aria-label={t(message?'poll.preview':'surface.custom')} hidden={reason!=='custom'}/>
    {message&&state.poll&&<Poll view={state.poll} controls={chat.controls}/>}
  </section>;
}
