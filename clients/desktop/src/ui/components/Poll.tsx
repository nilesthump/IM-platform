import React from 'react';
import {pollStatus,type PollView} from '../../../../shared/plugin-sdk/src/poll.js';
import type {DesktopSurface} from '../../application/ui/surface.js';
import {useText} from '../i18n/context.js';

export function Poll({view,controls}:{view:PollView;controls:DesktopSurface['controls']}) {
  const t=useText();
  const {data,choice,state}=view;
  const selectable=data.canVote&&state==='ready';
  return <section className="poll-panel" aria-label={t('poll.title')}>
    <div className="poll-question"><strong><bdi>{data.question}</bdi></strong>
      <span role="status">{t(pollStatus(view))}{choice!==undefined&&<> · <bdi>{data.options[choice]}</bdi></>}</span>
    </div>
    <div className="poll-options">
      {data.options.map((name,index)=>
        <button type="button" className="quiet" aria-pressed={choice===index} key={index}
                disabled={!selectable} onClick={e=>{if(e.isTrusted)controls.choose(view,index===0?0:1);}}>
          <bdi>{choice===index?'✓ ':''}{name}</bdi>
          <span>{data.counts[index]===1?t('poll.one'):t('poll.count',{count:data.counts[index]})}</span>
        </button>)}
      {choice!==undefined&&data.canVote&&(selectable||state==='unconfirmed')&&
        <button type="button" className="poll-confirm" onClick={e=>{if(e.isTrusted)void controls.confirm(view);}}>
          {t(selectable?'poll.confirm':'poll.retry')}
        </button>}
    </div>
  </section>;
}
