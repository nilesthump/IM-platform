import {id} from '../../protocol-sdk/src/group/wire.js';
import {object, parse, positive} from '../../protocol-sdk/src/send/wire.js';
import {check, utf8} from './preflight.js';
import type {Get} from './surface.js';

export interface PluginReference {
  pluginId: string;
  pluginVersion: string;
  rendererRef: string;
  fallbackText: string;
}
export interface VisibleMessage {
  conversationId: string;
  messageId: string;
  seq: number | bigint;
  text: string;
}

// The caller supplies a committed row from its currently visible conversation.
// This query grants no executable capability, including for opaque legacy values.
export async function readHistory(get:Get, actor:string, row:VisibleMessage, signal:AbortSignal):Promise<PluginReference|null> {
  signal.throwIfAborted();
  const {conversationId, messageId, seq, text} = row;
  check((typeof seq === 'bigint' || Number.isSafeInteger(seq)) && seq > 0, 'sequence');
  const requestId = crypto.randomUUID();
  const path = '/v1/conversations/' + id(conversationId) + '/messages/' + id(messageId) + '/plugin-history?requestId=' + requestId;
  const limit = 6 * 1024 * 1024;
  const bytes = await get(id(actor), path, limit, signal);
  signal.throwIfAborted();
  check(bytes.length <= limit, 'size');
  const data = object(parse(utf8(bytes), limit, {allowNull:true, maxValues:32}),
    ['requestId','conversationId','messageId','seq','plugin']);
  check(data.requestId === requestId && data.conversationId === conversationId &&
    data.messageId === messageId && positive(data.seq) === BigInt(seq), 'binding');
  if (data.plugin === null) return null;
  const {pluginId, pluginVersion, rendererRef, fallbackText} =
    object(data.plugin, ['pluginId','pluginVersion','rendererRef','fallbackText']);
  const valid = (s:unknown): s is string => typeof s === 'string' && s.length > 0 && !/[\ud800-\udfff]/u.test(s);
  check(valid(pluginId) && valid(pluginVersion) && valid(rendererRef) && valid(fallbackText) &&
    fallbackText === text && [...fallbackText].length <= 4096, 'reference');
  return {pluginId, pluginVersion, rendererRef, fallbackText};
}
