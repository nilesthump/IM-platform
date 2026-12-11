use std::{env,fs,sync::mpsc,thread,time::Duration};
use serde_json::{json,Value};
use sha2::{Digest,Sha256};
use webview2_com::{Microsoft::Web::WebView2::Win32::*, *};
use windows::{core::{w,HSTRING},Win32::{Foundation::RECT,System::Com::{CoInitializeEx,COINIT_APARTMENTTHREADED},UI::WindowsAndMessaging::*}};

const FIXTURE:&str=include_str!("../renderer.html");
fn allowed(grant:bool, bytes:&str)->bool {grant && format!("{:x}",Sha256::digest(bytes.as_bytes()))==include_str!("../renderer.sha256").trim()}
fn main()->std::result::Result<(),Box<dyn std::error::Error>> {
 let space=env::var("PROBE_SPACE")?;
 if space != "A" && space != "B" {return Err("PROBE_SPACE must be A or B".into());}
 // One synthetic grant exists for A. B uses the very same renderer bytes.
 let active_grants=["A"];
 let output=env::var_os("PROBE_RECEIPT").expect("PROBE_RECEIPT");
 let profile=env::var_os("PROBE_PROFILE").expect("PROBE_PROFILE");
 thread::spawn(|| {thread::sleep(Duration::from_secs(40));eprintln!("native renderer deadline");std::process::exit(4);});
 unsafe {
  CoInitializeEx(None,COINIT_APARTMENTTHREADED).ok()?;
  let window=CreateWindowExW(Default::default(),w!("STATIC"),w!("Original message"),WS_OVERLAPPEDWINDOW,0,0,480,320,None,None,None,None)?;
  let fallback=|| {let mut title=[0u16;64];let n=GetWindowTextW(window,&mut title);String::from_utf16(&title[..n as usize]).unwrap()};
  assert!(!allowed(false,FIXTURE) && !allowed(true,&format!("{} ",FIXTURE)) && fallback()=="Original message");
  let fixture_hash=format!("{:x}",Sha256::digest(FIXTURE.as_bytes()));
  if !allowed(active_grants.contains(&space.as_str()),FIXTURE) {
    let label=fallback();assert_eq!(label,"Original message");
    let absent=!std::path::Path::new(&profile).try_exists()?;assert!(absent);
    DestroyWindow(window)?;
    let receipt=json!({"result":"DENIED","space":space,"fixtureSha256":fixture_hash,"nativeFallback":label,"profileAbsentAtExit":absent});
    fs::write(output,serde_json::to_vec_pretty(&receipt)?)?;
    return Ok(());
  }
  let (tx,rx)=mpsc::channel();
  CreateCoreWebView2EnvironmentCompletedHandler::wait_for_async_operation(Box::new(move |handler|
    CreateCoreWebView2EnvironmentWithOptions(None,&HSTRING::from(profile),None,&handler).map_err(webview2_com::Error::WindowsError)),
    Box::new(move |status,e| {status?;tx.send(e.expect("environment")).unwrap(); Ok(())}))?;
  let environment=rx.recv()?;
  let (tx,rx)=mpsc::channel();
  CreateCoreWebView2ControllerCompletedHandler::wait_for_async_operation(Box::new(move |h|
    environment.CreateCoreWebView2Controller(window,&h).map_err(webview2_com::Error::WindowsError)),
    Box::new(move |status,c| {status?;tx.send(c.expect("controller")).unwrap();Ok(())}))?;
  let controller=rx.recv()?; controller.SetBounds(RECT{left:0,top:0,right:480,bottom:320})?;
  controller.SetIsVisible(true)?;
  let core=controller.CoreWebView2()?; let settings=core.Settings()?;
  settings.SetAreHostObjectsAllowed(false)?;settings.SetIsWebMessageEnabled(false)?;
  let mut host=Default::default();let mut ipc=Default::default(); settings.AreHostObjectsAllowed(&mut host)?;settings.IsWebMessageEnabled(&mut ipc)?;
  assert!(!host.as_bool()&&!ipc.as_bool());
  let (tx,rx)=mpsc::channel();let mut token=0;
  core.add_NavigationCompleted(&NavigationCompletedEventHandler::create(Box::new(move |_s,args| {
      let mut ok=Default::default();args.expect("navigation event").IsSuccess(&mut ok)?;tx.send(ok.as_bool()).unwrap();Ok(())})),&mut token)?;
  core.NavigateToString(&HSTRING::from(FIXTURE))?; assert!(wait_with_pump(rx)?);core.remove_NavigationCompleted(token)?;
  let read=r#"(()=>{const p=document.getElementById("slot"),r=p.getBoundingClientRect();return {text:p.innerText,width:r.width,height:r.height,origin:window.origin,tauriGlobal:typeof window.__TAURI__,tauriInternals:typeof window.__TAURI_INTERNALS__,hostMarker:typeof window.__probeHostDocument,agent:navigator.userAgent}})()"#;
  let (tx,rx)=mpsc::channel();
  ExecuteScriptCompletedHandler::wait_for_async_operation(Box::new(move |h|
    core.ExecuteScript(&HSTRING::from(read),&h).map_err(webview2_com::Error::WindowsError)),
    Box::new(move |status,s| {status?;tx.send(s).unwrap();Ok(())}))?;
  let observed:Value=serde_json::from_str(&rx.recv()?)?;
  assert_eq!(observed["text"],"Approved activity");assert!(observed["width"].as_f64().unwrap()>0.0 && observed["height"].as_f64().unwrap()>0.0);
  for k in ["tauriGlobal","tauriInternals","hostMarker"] {assert_eq!(observed[k],"undefined");}
  let grant=false; assert!(!allowed(grant,FIXTURE));controller.Close()?;drop(controller);
  assert_eq!(fallback(),"Original message");DestroyWindow(window)?;
  let receipt=json!({"result":"PASS","space":space,"runtime":"independent native WebView2 controller","fixtureSha256":include_str!("../renderer.sha256").trim(),"nativeHostObjectsAllowed":host.as_bool(),"nativeWebMessageEnabled":ipc.as_bool(),"beforeGrantFallback":true,"mismatchFallback":true,"revocationControllerClose":"S_OK","restoredNativeText":"Original message","rendered":observed});
  fs::write(output,serde_json::to_vec_pretty(&receipt)?)?;println!("{}",receipt);
 }
 Ok(())
}