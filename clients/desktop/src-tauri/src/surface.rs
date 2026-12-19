//! Windows-only browser controls. TypeScript owns the session, authorization,
//! package verification and layout. No Tauri webview is created for guest code.
use std::{
    cell::{Cell, RefCell},
    collections::HashMap,
    fs, io,
    path::PathBuf,
    rc::Rc,
    thread,
    time::{Duration, SystemTime, UNIX_EPOCH},
};
use tauri::{ipc::Channel, AppHandle, Manager, WebviewWindow};
use webview2_com::{Microsoft::Web::WebView2::Win32::*, *};
use windows::{
    core::{w, Error, Interface, Result as WinResult, HSTRING},
    Win32::{
        Foundation::{E_ACCESSDENIED, E_OUTOFMEMORY, HWND, RECT},
        UI::{Shell::SHCreateMemStream, WindowsAndMessaging::*},
    },
};

const PAGE: &str = "https://surface.invalid/";
const CSP: &str = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'none'; base-uri 'none'; form-action 'none'";
const LIMITS: &str = "sandbox allow-scripts; worker-src 'none'; frame-src 'none'; object-src 'none'; frame-ancestors 'none'";

// The fixed loader has no bridge. Both signals are local, one-way, and carry
// no guest data: a title change after script load, a cancelled navigation on
// failure. A load signal is not a promise of future successful execution.
const BOOT: &str = r#""use strict";
(() => {
  const fail = location.replace.bind(location, '/failed');
  for (const event of ['error','unhandledrejection','securitypolicyviolation','pagehide'])
    addEventListener(event, fail, true);
  const start = async () => {
    if (window.chrome) Reflect.deleteProperty(window.chrome,'webview');
    if (window.origin !== 'null' || window.chrome?.webview || window.__TAURI__ || window.__TAURI_INTERNALS__ || window.ipc)
      throw new Error('Isolation unavailable');
    for (const name of ['RTCPeerConnection','webkitRTCPeerConnection','WebTransport'])
      Object.defineProperty(window,name,{value:undefined,configurable:false,writable:false});
    const root = document.getElementById('view');
    const load = (node,parent) => new Promise((resolve,reject) => {
      node.onload = resolve;
      node.onerror = () => reject(new Error('Resource failed'));
      parent.appendChild(node);
    });
    if (root.dataset.style === '1') {
      const sheet = document.createElement('link');
      sheet.rel = 'stylesheet';
      sheet.href = '/style';
      await load(sheet,document.head);
    }
    for (let i = 0; i < Number(root.dataset.images); ++i) {
      const img = document.createElement('img');
      img.alt = '';
      img.src = '/image/'+i;
      await load(img,root);
    }
    const script = document.createElement('script');
    script.src = '/entry';
    await load(script,document.head);
    document.title = 'surface-loaded';
  };
  void start().catch(error => { fail(); throw error; });
})();"#;

struct File {
    context: COREWEBVIEW2_WEB_RESOURCE_CONTEXT,
    mime: &'static str,
    bytes: Vec<u8>,
}
type Files = HashMap<String, File>;

fn resources(script: Vec<u8>, style: Option<Vec<u8>>, images: Vec<Vec<u8>>) -> Files {
    let mut files = Files::new();
    let mut put = |path: &str, context, mime, bytes| {
        files.insert(
            format!("{PAGE}{path}"),
            File {
                context,
                mime,
                bytes,
            },
        );
    };
    let html = format!(
        r#"<!doctype html><meta charset="utf-8"><div id="view" data-style="{}" data-images="{}"></div><script src="/boot"></script>"#,
        u8::from(style.is_some()),
        images.len()
    );
    put(
        "",
        COREWEBVIEW2_WEB_RESOURCE_CONTEXT_DOCUMENT,
        "text/html",
        html.into_bytes(),
    );
    put(
        "boot",
        COREWEBVIEW2_WEB_RESOURCE_CONTEXT_SCRIPT,
        "text/javascript",
        BOOT.as_bytes().to_vec(),
    );
    put(
        "entry",
        COREWEBVIEW2_WEB_RESOURCE_CONTEXT_SCRIPT,
        "text/javascript",
        script,
    );
    if let Some(bytes) = style {
        put(
            "style",
            COREWEBVIEW2_WEB_RESOURCE_CONTEXT_STYLESHEET,
            "text/css",
            bytes,
        );
    }
    for (i, bytes) in images.into_iter().enumerate() {
        put(
            &format!("image/{i}"),
            COREWEBVIEW2_WEB_RESOURCE_CONTEXT_IMAGE,
            "image/bmp",
            bytes,
        );
    }
    files
}

// All COM access, including cancellation, runs on the existing Tauri STA.
// Creation callbacks hold the directory and child HWND until completion.
thread_local! {
    static ACTIVE: RefCell<Option<Rc<Guest>>> = const { RefCell::new(None) };
    static LAST: Cell<u32> = const { Cell::new(0) };
    static PROFILES: Cell<usize> = const { Cell::new(0) };
    static EXIT: Cell<Option<i32>> = const { Cell::new(None) };
}
type Remove = Box<dyn FnOnce() -> WinResult<()>>;
struct Guest {
    id: u32,
    app: AppHandle,
    events: Channel<String>,
    dir: PathBuf,
    child: Cell<Option<HWND>>,
    live: Cell<bool>,
    started: Cell<bool>,
    loaded: Cell<bool>,
    controller: RefCell<Option<ICoreWebView2Controller>>,
    handlers: RefCell<Vec<Remove>>,
    files: RefCell<Files>,
}

fn cleanup(dir: PathBuf) -> io::Result<()> {
    // Chromium can briefly retain file handles after Close, even in private
    // mode. Retry sharing violations, access denied and directory-not-empty
    // during shutdown only. Never enumerate or delete any sibling profile.
    for _ in 0..100 {
        match fs::remove_dir_all(&dir) {
            Err(e) if matches!(e.raw_os_error(), Some(5 | 32 | 145)) => {
                thread::sleep(Duration::from_millis(100))
            }
            result => return result,
        }
    }
    fs::remove_dir_all(dir)
}

impl Drop for Guest {
    fn drop(&mut self) {
        let child = self.child.take().map(|h| unsafe { DestroyWindow(h) });
        let dir = self.dir.clone();
        let app = self.app.clone();
        thread::spawn(move || {
            let result = cleanup(dir);
            let handle = app.clone();
            app.run_on_main_thread(move || {
                result.expect("WebView2 temporary data removal failed");
                PROFILES.set(PROFILES.get() - 1);
                if PROFILES.get() == 0 {
                    if let Some(code) = EXIT.get() {
                        handle.exit(code);
                    }
                }
            })
            .expect("Cannot confirm WebView2 cleanup");
        });
        if let Some(result) = child {
            result.expect("Destroy guest child window");
        }
    }
}
fn close() {
    let guest = ACTIVE.take();
    if let Some(g) = guest {
        g.live.set(false);
        g.files.borrow_mut().clear();
        let control = g.controller.take();
        let mut errors = Vec::new();
        if let Some(c) = &control {
            if let Err(e) = unsafe { c.SetIsVisible(false) } {
                errors.push(e);
            }
        }
        for remove in g.handlers.take().into_iter().rev() {
            if let Err(e) = remove() {
                errors.push(e);
            }
        }
        if let Some(c) = control {
            if let Err(e) = unsafe { c.Close() } {
                errors.push(e);
            }
        }
        assert!(errors.is_empty(), "WebView2 release failed: {errors:?}");
    }
}
fn current(id: u32) -> Option<Rc<Guest>> {
    ACTIVE.with_borrow(|g| g.as_ref().filter(|g| g.id == id && g.live.get()).cloned())
}
pub fn exit(code: i32) -> bool {
    EXIT.set(Some(code));
    close();
    PROFILES.get() != 0
}
pub fn reset() {
    close();
    LAST.set(0);
}

impl Guest {
    fn reject(&self, reason: String) {
        if self.live.replace(false) {
            self.files.borrow_mut().clear();
            if let Some(c) = self.controller.borrow().as_ref() {
                unsafe { c.SetIsVisible(false) }.expect("Cannot hide rejected guest");
            }
            self.events
                .send(reason)
                .expect("Cannot report WebView2 failure");
        }
    }
    fn finish(&self, stage: &str, result: WinResult<()>) -> WinResult<()> {
        if let Err(error) = result {
            // A retired handler has no consumer. Return its original HRESULT
            // to WebView2, never reattach it to a later session.
            if !self.live.get() {
                return Err(error);
            }
            self.reject(format!("{stage}-{:08x}", error.code().0));
        }
        Ok(())
    }

    unsafe fn create(self: &Rc<Self>, parent: HWND) -> WinResult<()> {
        let options = CoreWebView2EnvironmentOptions::default();
        options.set_exclusive_user_data_folder_access(true);
        let options: ICoreWebView2EnvironmentOptions = options.into();
        let g = self.clone();
        let handler = CreateCoreWebView2EnvironmentCompletedHandler::create(Box::new(
            move |status, environment| {
                let result = status.and_then(|()| {
                    if !g.live.get() {
                        return Ok(());
                    }
                    g.attach(parent, environment.expect("Missing WebView2 environment"))
                });
                g.finish("environment", result)
            },
        ));
        CreateCoreWebView2EnvironmentWithOptions(
            None,
            &HSTRING::from(self.dir.as_os_str()),
            &options,
            &handler,
        )
    }

    unsafe fn attach(
        self: &Rc<Self>,
        parent: HWND,
        env: ICoreWebView2Environment,
    ) -> WinResult<()> {
        // Policy or an environment override must not silently select the host profile.
        let mut path = Default::default();
        env.cast::<ICoreWebView2Environment7>()?
            .UserDataFolder(&mut path)?;
        if PathBuf::from(take_pwstr(path)) != self.dir {
            return Err(Error::from_hresult(E_ACCESSDENIED));
        }
        let builder = env.cast::<ICoreWebView2Environment10>()?;
        let options = builder.CreateCoreWebView2ControllerOptions()?;
        options.SetIsInPrivateModeEnabled(true)?;
        let child = CreateWindowExW(
            Default::default(),
            w!("STATIC"),
            None,
            WS_CHILD | WS_CLIPCHILDREN | WS_CLIPSIBLINGS,
            0,
            0,
            1,
            1,
            Some(parent),
            None,
            None,
            None,
        )?;
        self.child.set(Some(child));
        let g = self.clone();
        let handler = CreateCoreWebView2ControllerCompletedHandler::create(Box::new(
            move |status, control| {
                if !g.live.get() || status.is_err() {
                    if let Some(c) = control {
                        c.Close().expect("Close late WebView2 controller");
                    }
                    return g.finish("controller", status);
                }
                let c = control.expect("Missing WebView2 controller");
                g.controller.replace(Some(c.clone()));
                let result = g.secure(c, env);
                g.finish("isolation", result)?;
                if g.live.get() {
                    g.events
                        .send("ready".into())
                        .expect("Cannot report WebView2 readiness");
                }
                Ok(())
            },
        ));
        builder.CreateCoreWebView2ControllerWithOptions(child, &options, &handler)
    }

    unsafe fn secure(
        self: &Rc<Self>,
        controller: ICoreWebView2Controller,
        env: ICoreWebView2Environment,
    ) -> WinResult<()> {
        controller.SetIsVisible(false)?;
        controller
            .cast::<ICoreWebView2Controller4>()?
            .SetAllowExternalDrop(false)?;
        let core = controller.CoreWebView2()?.cast::<ICoreWebView2_22>()?;
        let settings = core.Settings()?.cast::<ICoreWebView2Settings5>()?;
        settings.SetAreHostObjectsAllowed(false)?;
        settings.SetIsWebMessageEnabled(false)?;
        settings.SetAreDevToolsEnabled(false)?;
        settings.SetAreDefaultContextMenusEnabled(false)?;
        settings.SetAreDefaultScriptDialogsEnabled(false)?;
        settings.SetAreBrowserAcceleratorKeysEnabled(false)?;
        settings.SetIsBuiltInErrorPageEnabled(false)?;
        settings.SetIsPasswordAutosaveEnabled(false)?;
        settings.SetIsGeneralAutofillEnabled(false)?;
        settings.SetIsStatusBarEnabled(false)?;
        settings.SetIsZoomControlEnabled(false)?;

        // Each successfully registered token must also be removed on a partial
        // setup failure. A handler never holds its own controller alive.
        macro_rules! on {
            ($add:ident,$remove:ident,$handler:ident,$callback:expr) => {{
                let mut token = 0;
                core.$add(&$handler::create(Box::new($callback)), &mut token)?;
                let source = core.clone();
                self.handlers
                    .borrow_mut()
                    .push(Box::new(move || source.$remove(token)));
            }};
        }
        let g = Rc::downgrade(self);
        let first = Cell::new(true);
        on!(
            add_NavigationStarting,
            remove_NavigationStarting,
            NavigationStartingEventHandler,
            move |_, args| {
                let args = args.expect("Navigation event");
                args.SetCancel(true).expect("Cannot block guest navigation");
                if let Some(g) = g.upgrade() {
                    let mut uri = Default::default();
                    let result = args.Uri(&mut uri).and_then(|()| {
                        let url = take_pwstr(uri);
                        if g.live.get() && g.started.get() && first.replace(false) && url == PAGE {
                            args.SetCancel(false)
                        } else {
                            g.reject(
                                if url == "https://surface.invalid/failed" {
                                    "renderer"
                                } else {
                                    "navigation"
                                }
                                .into(),
                            );
                            Ok(())
                        }
                    });
                    g.finish("navigation", result)?;
                }
                Ok(())
            }
        );
        on!(
            add_FrameNavigationStarting,
            remove_FrameNavigationStarting,
            NavigationStartingEventHandler,
            |_, a| {
                a.expect("Frame navigation")
                    .SetCancel(true)
                    .expect("Cannot block guest frame");
                Ok(())
            }
        );
        on!(
            add_NewWindowRequested,
            remove_NewWindowRequested,
            NewWindowRequestedEventHandler,
            |_, a| {
                a.expect("Window event")
                    .SetHandled(true)
                    .expect("Cannot block guest window");
                Ok(())
            }
        );
        on!(
            add_LaunchingExternalUriScheme,
            remove_LaunchingExternalUriScheme,
            LaunchingExternalUriSchemeEventHandler,
            |_, a| {
                a.expect("External URI")
                    .SetCancel(true)
                    .expect("Cannot block external URI");
                Ok(())
            }
        );
        on!(
            add_DownloadStarting,
            remove_DownloadStarting,
            DownloadStartingEventHandler,
            |_, a| {
                a.expect("Download event")
                    .SetCancel(true)
                    .expect("Cannot block guest download");
                Ok(())
            }
        );
        on!(
            add_PermissionRequested,
            remove_PermissionRequested,
            PermissionRequestedEventHandler,
            |_, a| {
                a.expect("Permission event")
                    .SetState(COREWEBVIEW2_PERMISSION_STATE_DENY)
                    .expect("Cannot deny guest permission");
                Ok(())
            }
        );
        let g = Rc::downgrade(self);
        on!(
            add_ProcessFailed,
            remove_ProcessFailed,
            ProcessFailedEventHandler,
            move |_, _| {
                if let Some(g) = g.upgrade() {
                    g.reject("process".into());
                }
                Ok(())
            }
        );
        let g = Rc::downgrade(self);
        on!(
            add_NavigationCompleted,
            remove_NavigationCompleted,
            NavigationCompletedEventHandler,
            move |_, a| {
                if let Some(g) = g.upgrade() {
                    let mut success = Default::default();
                    let result = a.expect("Navigation completion").IsSuccess(&mut success);
                    g.finish("navigation", result)?;
                    if !success.as_bool() {
                        g.reject("navigation".into());
                    }
                }
                Ok(())
            }
        );
        let g = Rc::downgrade(self);
        on!(
            add_DocumentTitleChanged,
            remove_DocumentTitleChanged,
            DocumentTitleChangedEventHandler,
            move |sender, _| {
                if let Some(g) = g.upgrade() {
                    let mut title = Default::default();
                    let result =
                        sender
                            .expect("Title sender")
                            .DocumentTitle(&mut title)
                            .map(|()| {
                                if take_pwstr(title) == "surface-loaded"
                                    && g.live.get()
                                    && g.files.borrow().is_empty()
                                    && !g.loaded.replace(true)
                                {
                                    g.events
                                        .send("loaded".into())
                                        .expect("Cannot report guest load");
                                }
                            });
                    g.finish("title", result)?;
                }
                Ok(())
            }
        );

        core.AddWebResourceRequestedFilterWithRequestSourceKinds(
            w!("*"),
            COREWEBVIEW2_WEB_RESOURCE_CONTEXT_ALL,
            COREWEBVIEW2_WEB_RESOURCE_REQUEST_SOURCE_KINDS_ALL,
        )?;
        let source = core.clone();
        self.handlers.borrow_mut().push(Box::new(move || {
            source.RemoveWebResourceRequestedFilterWithRequestSourceKinds(
                w!("*"),
                COREWEBVIEW2_WEB_RESOURCE_CONTEXT_ALL,
                COREWEBVIEW2_WEB_RESOURCE_REQUEST_SOURCE_KINDS_ALL,
            )
        }));
        let g = Rc::downgrade(self);
        on!(
            add_WebResourceRequested,
            remove_WebResourceRequested,
            WebResourceRequestedEventHandler,
            move |_, args| {
                let args = args.expect("Missing resource request");
                // Install the denial before reading any untrusted request field.
                let denied = env
                    .CreateWebResourceResponse(
                        None,
                        403,
                        w!("Forbidden"),
                        w!("Cache-Control: no-store"),
                    )
                    .expect("Create denial");
                args.SetResponse(&denied)
                    .expect("Cannot deny guest request");
                if let Some(g) = g.upgrade() {
                    if g.live.get() {
                        g.finish("resource", g.serve(&env, &args))?;
                    }
                }
                Ok(())
            }
        );
        Ok(())
    }

    unsafe fn serve(
        &self,
        env: &ICoreWebView2Environment,
        args: &ICoreWebView2WebResourceRequestedEventArgs,
    ) -> WinResult<()> {
        let mut source = Default::default();
        args.cast::<ICoreWebView2WebResourceRequestedEventArgs2>()?
            .RequestedSourceKind(&mut source)?;
        if source != COREWEBVIEW2_WEB_RESOURCE_REQUEST_SOURCE_KINDS_DOCUMENT {
            return Ok(());
        }
        let request = args.Request()?;
        let mut verb = Default::default();
        request.Method(&mut verb)?;
        if take_pwstr(verb) != "GET" {
            return Ok(());
        }
        let mut uri = Default::default();
        request.Uri(&mut uri)?;
        let mut context = Default::default();
        args.ResourceContext(&mut context)?;
        let Some(file) = self.files.borrow_mut().remove(&take_pwstr(uri)) else {
            return Ok(());
        };
        if context != file.context {
            return Err(Error::from_hresult(E_ACCESSDENIED));
        }
        let stream = SHCreateMemStream(Some(&file.bytes))
            .ok_or_else(|| Error::from_hresult(E_OUTOFMEMORY))?;
        let mut headers=format!("Content-Type: {}\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nReferrer-Policy: no-referrer\r\nX-DNS-Prefetch-Control: off",file.mime);
        if context == COREWEBVIEW2_WEB_RESOURCE_CONTEXT_DOCUMENT {
            headers.push_str(&format!(
                "\r\nContent-Security-Policy: {CSP}\r\nContent-Security-Policy: {LIMITS}"
            ));
        }
        let response =
            env.CreateWebResourceResponse(&stream, 200, w!("OK"), &HSTRING::from(headers))?;
        args.SetResponse(&response)
    }

    unsafe fn place(&self, [x, y, width, height]: [i32; 4]) -> WinResult<()> {
        let controller = self.controller.borrow();
        let c = controller
            .as_ref()
            .expect("Position before guest readiness");
        if !self.loaded.get() || x < 0 || y < 0 || width <= 0 || height <= 0 {
            return c.SetIsVisible(false);
        }
        c.SetBounds(RECT {
            left: 0,
            top: 0,
            right: width,
            bottom: height,
        })?;
        SetWindowPos(
            self.child.get().expect("Guest window"),
            Some(HWND_TOP),
            x,
            y,
            width,
            height,
            SWP_NOACTIVATE | SWP_SHOWWINDOW,
        )?;
        c.SetIsVisible(true)
    }
}

#[tauri::command]
pub fn surface_prepare(
    window: WebviewWindow,
    id: u32,
    events: Channel<String>,
) -> std::result::Result<(), String> {
    let app = window.app_handle().clone();
    let handle = app.clone();
    app.run_on_main_thread(move || {
        if EXIT.get().is_some() || id <= LAST.get() {
            return;
        }
        LAST.set(id);
        close();
        let parent = window.hwnd().expect("Missing app window");
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("System clock")
            .as_nanos();
        let dir = std::env::temp_dir().join(format!("im-surface-{}-{nonce}", std::process::id()));
        if let Err(error) = fs::create_dir(&dir) {
            events
                .send(format!("directory-{:?}", error.kind()))
                .expect("Cannot report profile failure");
            return;
        }
        PROFILES.set(PROFILES.get() + 1);
        let g = Rc::new(Guest {
            id,
            app: handle,
            events,
            dir,
            child: Cell::new(None),
            live: Cell::new(true),
            started: Cell::new(false),
            loaded: Cell::new(false),
            controller: RefCell::new(None),
            handlers: RefCell::new(Vec::new()),
            files: RefCell::new(Files::new()),
        });
        ACTIVE.set(Some(g.clone()));
        g.finish("environment", unsafe { g.create(HWND(parent.0)) })
            .expect("WebView2 creation failed after retirement");
    })
    .map_err(|e| e.to_string())
}
#[tauri::command]
pub fn surface_load(
    app: AppHandle,
    id: u32,
    script: Vec<u8>,
    style: Option<Vec<u8>>,
    images: Vec<Vec<u8>>,
) -> std::result::Result<(), String> {
    app.run_on_main_thread(move || {
        if let Some(g) = current(id) {
            assert!(!g.started.replace(true), "Duplicate guest load");
            g.files.replace(resources(script, style, images));
            let control = g
                .controller
                .borrow()
                .as_ref()
                .expect("Load before guest readiness")
                .clone();
            g.finish("navigate", unsafe {
                control
                    .CoreWebView2()
                    .and_then(|core| core.Navigate(&HSTRING::from(PAGE)))
            })
            .expect("WebView2 navigation failed after retirement");
        }
    })
    .map_err(|e| e.to_string())
}
#[tauri::command]
pub fn surface_place(app: AppHandle, id: u32, bounds: [i32; 4]) -> std::result::Result<(), String> {
    app.run_on_main_thread(move || {
        if let Some(g) = current(id) {
            g.finish("layout", unsafe { g.place(bounds) })
                .expect("WebView2 layout failed after retirement");
        }
    })
    .map_err(|e| e.to_string())
}
#[tauri::command]
pub fn surface_close(app: AppHandle, id: u32) -> std::result::Result<(), String> {
    app.run_on_main_thread(move || {
        if id >= LAST.get() {
            LAST.set(id);
            close();
        }
    })
    .map_err(|e| e.to_string())
}
