// A message binding is authorized by the poll resource, never by the group selection.
import {id} from '../../protocol-sdk/src/group/wire.js';
import {object, parse} from '../../protocol-sdk/src/send/wire.js';
import type {PluginReference} from './history.js';
import {check, SurfaceFailure, utf8, type Selection} from './preflight.js';
import {loadPackage, selectionFor, type Get} from './surface.js';

export interface PollTarget {
  group:string;
  messageId:string;
  reference:PluginReference;
}
export interface Poll extends PollTarget {
  revision:bigint;
  selection:Selection;
  question:string;
  options:[string,string];
  counts:[number,number];
  ownVote:'NONE'|'ACCEPTED'|'COUNTED'|'FAILED';
  canVote:boolean;
}
export type Choice = 0|1;
interface Vote {requestId:string; choice:Choice; conflict?:boolean}
export type Votes = Map<string,Vote>;
export interface PollView {
  data:Poll;
  choice?:Choice;
  state:'ready'|'sending'|'unconfirmed'|'conflict';
}
export function pollStatus({state,data,choice}:PollView) {
  if (state!=='ready') return 'poll.'+state;
  if (data.ownVote!=='NONE') return 'poll.'+data.ownVote.toLowerCase();
  if (!data.canVote) return 'poll.readOnly';
  return choice===undefined?'poll.choose':'poll.selected';
}
export interface PollFailure {reason:string; status:string}
export function pollFailure(reason:string, awaitingVote:boolean):PollFailure {
  if (reason==='http-403') return {reason,status:'poll.unavailable'};
  // After POST, an unexpected HTTP status (including the gateways' empty
  // 502) or a malformed receipt/progress reply cannot establish rollback.
  const uncertain=awaitingVote && reason!=='http-401' && (reason.startsWith('http-') ||
    ['transport','timeout','wire','utf8','cache','response','size','redirect','vote-receipt','vote-progress',
      'binding','selection','revision','poll-options','poll-status','poll-text','poll-count'].includes(reason));
  return {reason,status:uncertain?'poll.unconfirmed':'poll.loadFailed'};
}
type Post = (path:string, body:string, signal:AbortSignal)=>Promise<Uint8Array>;

export function pollPath(group:string, messageId:string) {
  return '/v1/groups/'+id(group)+'/messages/'+id(messageId)+'/poll';
}

function text(value:unknown, limit:number) {
  check(typeof value==='string' && value.length>0 && [...value].length<=limit && !/[\ud800-\udfff]/u.test(value),'poll-text');
  return value;
}
function count(value:unknown) {
  check(typeof value==='bigint' && value>=0n && value<=9007199254740991n,'poll-count');
  return Number(value);
}

// Selected by a real visible history row. Even a syntactically valid old
// reference grants nothing without Core's original creation and live grants.
export class Polls {
  constructor(private readonly client:'WEB'|'DESKTOP', private readonly actor:string,
              private readonly get:Get, private readonly post:Post, readonly pending:Votes=new Map()) {}

  async read(target:PollTarget, signal:AbortSignal):Promise<Poll> {
    signal.throwIfAborted();
    const {group,messageId,reference}=target, requestId=crypto.randomUUID();
    const raw=await this.get(this.actor,pollPath(group,messageId)+'?requestId='+requestId,16384,signal);
    signal.throwIfAborted();
    const data=object(parse(utf8(raw),16384,{numbers:'unsigned',maxValues:32}),
      ['requestId','conversationId','messageId','pluginId','version','rendererHash','packageHash','purpose',
       'revision','question','options','counts','ownVote','canVote']);
    check(data.requestId===requestId && data.conversationId===group && data.messageId===messageId &&
      data.pluginId===reference.pluginId && data.version===reference.pluginVersion &&
      data.rendererHash===reference.rendererRef && typeof data.rendererHash==='string' &&
      /^[0-9a-f]{64}$/.test(data.rendererHash),'binding');
    const selection=selectionFor(data.pluginId,data.version,data.purpose,data.packageHash);
    const {revision,options,counts,ownVote,canVote}=data;
    check(typeof revision==='bigint' && revision>0n && revision<=9007199254740991n,'revision');
    check(Array.isArray(options) && options.length===2 && options[0]!==options[1] &&
      Array.isArray(counts) && counts.length===2,'poll-options');
    check((ownVote==='NONE'||ownVote==='ACCEPTED'||ownVote==='COUNTED'||ownVote==='FAILED') &&
      typeof canVote==='boolean' && (!canVote || ownVote==='NONE'),'poll-status');
    return {group,messageId,reference,selection,revision,ownVote,canVote,question:text(data.question,256),
      options:[text(options[0],128),text(options[1],128)],counts:[count(counts[0]),count(counts[1])]};
  }

  async revalidate(poll:Poll, signal:AbortSignal) {
    const next=await this.read(poll,signal);
    check(next.revision===poll.revision && next.selection.packageHash===poll.selection.packageHash &&
      next.selection.purpose===poll.selection.purpose && next.question===poll.question &&
      next.options.every((option,i)=>option===poll.options[i]),'authorization-changed');
    return next;
  }

  async load(target:PollTarget, signal:AbortSignal) {
    const original=await this.read(target,signal);
    const {bundle}=await loadPackage(this.get,this.actor,this.client,target.group,original.selection,signal,'message_renderer');
    signal.throwIfAborted();
    check(bundle && bundle.entry===target.reference.rendererRef,'renderer');
    return {bundle,data:await this.revalidate(original,signal)};
  }

  view(data:Poll):PollView {
    const key=pollPath(data.group,data.messageId);
    if (data.ownVote!=='NONE') this.pending.delete(key);
    const prior=this.pending.get(key);
    if (prior?.conflict) return {data,state:'conflict'};
    return prior ? {data,choice:prior.choice,state:'unconfirmed'} : {data,state:'ready'};
  }

  // Only the host's explicit confirmation reaches this call. Keep the original
  // request through an interrupted POST, navigation, or a subsequent NONE read.
  async vote(poll:Poll, choice:Choice, signal:AbortSignal, attempt:{awaitingVote:boolean}):Promise<PollView> {
    const path=pollPath(poll.group,poll.messageId);
    const data=await this.revalidate(poll,signal);
    if (!data.canVote) return this.view(data);
    const request:Vote=this.pending.get(path) ?? {choice,requestId:crypto.randomUUID()};
    check(!request.conflict && request.choice===choice && (choice===0||choice===1),'choice');
    signal.throwIfAborted();
    this.pending.set(path,request);
    attempt.awaitingVote=true;
    let raw;
    try { raw=await this.post(path,JSON.stringify(request),signal); }
    catch (error) {
      if (signal.aborted || !(error instanceof SurfaceFailure)) throw error;
      // Keep the contract's explicit POST failures separate from missing results.
      if (['http-400','http-401','http-403','http-409','http-500'].includes(error.reason))
        attempt.awaitingVote=false;
      // A conflict never permits a replacement vote, even after a NONE read.
      if (error.reason==='http-409') {
        request.conflict=true;
        return this.view(await this.revalidate(data,signal));
      }
      throw error;
    }
    signal.throwIfAborted();
    const result=object(parse(utf8(raw),16384,{numbers:'none',maxValues:8}),
      ['requestId','conversationId','messageId','status']);
    check(result.requestId===request.requestId && result.conversationId===data.group &&
      result.messageId===data.messageId && result.status==='ACCEPTED','vote-receipt');
    const current=await this.revalidate(data,signal);
    check(current.ownVote!=='NONE','vote-progress');
    return this.view(current);
  }
}
