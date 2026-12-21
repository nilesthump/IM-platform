import React from 'react';
import {pollStatus,type PollView} from '../../../../shared/plugin-sdk/src/poll.js';
import type {ChatSurface} from '../../application/surface.js';
import {useText} from '../i18n/context.js';

// Only the host shows ballot data or handles trusted user activation. The
// isolated preview lives in a sibling region and has no host-action channel.
export function Poll({view,controls}:{view:PollView;controls:ChatSurface['controls']}) {
  const t=useText(), {data,choice,state}=view;
  const selectable=state==='ready'&&data.canVote;
  return <div className="poll-panel" role="group" aria-label={t('poll.title')}>
    <strong><bdi>{data.question}</bdi></strong>
    <div className="poll-options">
      {data.options.map((option,i)=>{
        const count=data.counts[i];
        return <button key={i} type="button" disabled={!selectable} aria-pressed={choice===i}
                       onClick={event=>{if(event.isTrusted)controls.choose(view,i===0?0:1);}}>
          <bdi>{choice===i?'✓ ':''}{option}</bdi>
          <span>{count===1?t('poll.one'):t('poll.count',{count})}</span>
        </button>;
      })}
    </div>
    <div className="poll-footer">
      <span role="status">{t(pollStatus(view))}{choice!==undefined&&<> · <bdi>{data.options[choice]}</bdi></>}</span>
      {choice!==undefined&&data.canVote&&(selectable||state==='unconfirmed')&&
        <button type="button" onClick={event=>{if(event.isTrusted)void controls.confirm(view);}}>
          {t(selectable?'poll.confirm':'poll.retry')}
        </button>}
    </div>
  </div>;
}
