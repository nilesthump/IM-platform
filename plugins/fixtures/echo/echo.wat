(data (i32.const 132000) "\"/echo ")
(data (i32.const 132032) "{\"call\":{\"apiVersion\":\"1.0\",\"type\":\"action\",\"action\":\"send_message\"")
(data (i32.const 132128) "{\"text\":\"Echo: ")

(func (export "im_v1_event") (param $length i32) (local $start i32)
  (call $read (local.get $length))
  (if (i32.eqz (call $starts (global.get $event) (i32.const 131424))) (then unreachable))
  (if (i32.eqz (call $starts (global.get $text) (i32.const 132000))) (then return))
  (call $literal (i32.const 132032))
  (call $identity)
  (call $literal (i32.const 132128))
  ;; Replace the six-byte command with six non-command bytes. Preserve the
  ;; original JSON escapes, closing quote and maximum 4096-character length.
  (local.set $start (i32.add (global.get $text) (i32.const 7)))
  (call $append (local.get $start)
    (i32.sub (i32.add (call $end (global.get $text)) (i32.const 1)) (local.get $start)))
  (call $submit))
