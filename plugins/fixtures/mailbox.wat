;; Shared module fields. Only the validated, bounded ABI event is parsed.
;; Mailbox, Action being assembled and constants occupy one page each.
(import "im_v1" "call" (func $call (param i32) (result i32)))
(memory (export "memory") 3 3)
(global (export "im_v1_mailbox") i32 (i32.const 0))
(global $limit (mut i32) (i32.const 0))
(global $out (mut i32) (i32.const 65536))
(global $event (mut i32) (i32.const 0))
(global $eventId (mut i32) (i32.const 0))
(global $plugin (mut i32) (i32.const 0))
(global $version (mut i32) (i32.const 0))
(global $group (mut i32) (i32.const 0))
(global $text (mut i32) (i32.const 0))
(global $message (mut i32) (i32.const 0))
(global $choice (mut i32) (i32.const 0))
(global $result (mut i32) (i32.const 0))

;; Pattern literals include the closing quote. A match cannot be a longer key.
(data (i32.const 131072) "\"event\"")
(data (i32.const 131088) "\"eventId\"")
(data (i32.const 131104) "\"pluginId\"")
(data (i32.const 131120) "\"version\"")
(data (i32.const 131136) "\"conversationId\"")
(data (i32.const 131168) "\"text\"")
(data (i32.const 131184) "\"messageId\"")
(data (i32.const 131200) "\"choice\"")
(data (i32.const 131216) "\"type\"")

(func $starts (param $i i32) (param $literal i32) (result i32)
  (loop $next
    (if (i32.eqz (i32.load8_u (local.get $literal))) (then (return (i32.const 1))))
    (if (i32.ge_u (local.get $i) (global.get $limit)) (then (return (i32.const 0))))
    (if (i32.ne (i32.load8_u (local.get $i)) (i32.load8_u (local.get $literal)))
      (then (return (i32.const 0))))
    (local.set $literal (i32.add (local.get $literal) (i32.const 1)))
    (local.set $i (i32.add (local.get $i) (i32.const 1)))
    (br $next))
  unreachable)

(func $nonspace (param $i i32) (result i32)
  (loop $next
    (if (i32.ge_u (local.get $i) (global.get $limit)) (then unreachable))
    (if (i32.gt_u (i32.load8_u (local.get $i)) (i32.const 32)) (then (return (local.get $i))))
    (local.set $i (i32.add (local.get $i) (i32.const 1)))
    (br $next))
  unreachable)

;; Starting at a JSON string's opening quote, skip escapes as a unit.
(func $end (param $i i32) (result i32) (local $b i32)
  (loop $next
    (local.set $i (i32.add (local.get $i) (i32.const 1)))
    (if (i32.ge_u (local.get $i) (global.get $limit)) (then unreachable))
    (local.set $b (i32.load8_u (local.get $i)))
    (if (i32.eq (local.get $b) (i32.const 34)) (then (return (local.get $i))))
    (local.set $i (i32.add (local.get $i) (i32.eq (local.get $b) (i32.const 92))))
    (br $next))
  unreachable)

;; One pass over either profile's key order. Only the two approved event
;; shapes occur here. Both copies of conversationId must agree upstream.
(func $read (param $n i32) (local $i i32) (local $next i32) (local $v i32)
  (global.set $limit (local.get $n))
  (loop $scan
    (if (i32.eq (i32.load8_u (local.get $i)) (i32.const 34))
      (then
        (local.set $next (call $nonspace (i32.add (call $end (local.get $i)) (i32.const 1))))
        (if (i32.eq (i32.load8_u (local.get $next)) (i32.const 58))
          (then
            (local.set $v (call $nonspace (i32.add (local.get $next) (i32.const 1))))
            (if (call $starts (local.get $i) (i32.const 131072)) (then (global.set $event (local.get $v))))
            (if (call $starts (local.get $i) (i32.const 131088)) (then (global.set $eventId (local.get $v))))
            (if (call $starts (local.get $i) (i32.const 131104)) (then (global.set $plugin (local.get $v))))
            (if (call $starts (local.get $i) (i32.const 131120)) (then (global.set $version (local.get $v))))
            (if (call $starts (local.get $i) (i32.const 131136)) (then (global.set $group (local.get $v))))
            (if (call $starts (local.get $i) (i32.const 131168)) (then (global.set $text (local.get $v))))
            (if (call $starts (local.get $i) (i32.const 131184)) (then (global.set $message (local.get $v))))
            (if (call $starts (local.get $i) (i32.const 131216)) (then (global.set $result (local.get $v))))
            (if (call $starts (local.get $i) (i32.const 131200)) (then (global.set $choice (local.get $v))))))
        (local.set $i (local.get $next))))
    (local.set $i (i32.add (local.get $i) (i32.const 1)))
    (br_if $scan (i32.lt_u (local.get $i) (local.get $n)))))

(func $append (param $source i32) (param $size i32)
  (if (i32.gt_u (i32.add (global.get $out) (local.get $size)) (i32.const 131072)) (then unreachable))
  (memory.copy (global.get $out) (local.get $source) (local.get $size))
  (global.set $out (i32.add (global.get $out) (local.get $size))))

(func $literal (param $p i32) (local $i i32)
  (loop $more
    (local.set $i (i32.add (local.get $i) (i32.const 1)))
    (br_if $more (i32.load8_u (i32.add (local.get $p) (local.get $i)))))
  (call $append (local.get $p) (local.get $i)))

(func $string (param $p i32)
  (call $append (local.get $p) (i32.sub (i32.add (call $end (local.get $p)) (i32.const 1)) (local.get $p))))

(data (i32.const 131232) ",\"pluginId\":")
(data (i32.const 131264) ",\"version\":")
(data (i32.const 131296) ",\"conversationId\":")
(data (i32.const 131328) ",\"requestId\":")
(data (i32.const 131360) "},\"args\":")
(data (i32.const 131392) "}}")
(data (i32.const 131424) "\"message.created\"")
(func $identity
  (call $literal (i32.const 131232)) (call $string (global.get $plugin))
  (call $literal (i32.const 131264)) (call $string (global.get $version))
  (call $literal (i32.const 131296)) (call $string (global.get $group))
  (call $literal (i32.const 131328)) (call $string (global.get $eventId))
  (call $literal (i32.const 131360)))

(data (i32.const 131456) "\"action.committed\"")
(data (i32.const 131488) "\"rejected\"")
(func $submit (local $size i32)
  (call $literal (i32.const 131392))
  (local.set $size (i32.sub (global.get $out) (i32.const 65536)))
  (memory.copy (i32.const 0) (i32.const 65536) (local.get $size))
  ;; The host checks the full reply and correlates it to this request.
  ;; A policy refusal ends the handler without effect or a guest violation.
  (call $read (call $call (local.get $size)))
  (if (call $starts (global.get $result) (i32.const 131488)) (then return))
  (if (i32.eqz (call $starts (global.get $result) (i32.const 131456))) (then unreachable)))
