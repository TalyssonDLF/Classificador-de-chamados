#![cfg_attr(target_os = "windows", windows_subsystem = "windows")]

use tao::{
    dpi::LogicalSize,
    event::{Event, WindowEvent},
    event_loop::{ControlFlow, EventLoop},
    window::WindowBuilder,
};
use wry::{NewWindowResponse, WebContext, WebViewBuilder};

const HOME: &str = "https://nexo-chamados-dlf.onrender.com/";
const PORTAL: &str = "https://nexo-portal-dlf.onrender.com/";

fn allowed(url: &str) -> bool {
    [HOME, PORTAL].iter().any(|base| {
        url.strip_prefix(base)
            .is_some_and(|tail| tail.is_empty() || tail.starts_with('#') || tail.starts_with('?'))
    })
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let events = EventLoop::new();
    let window = WindowBuilder::new()
        .with_title("Nexo · Central de chamados")
        .with_inner_size(LogicalSize::new(1220., 800.))
        .with_min_inner_size(LogicalSize::new(400., 520.))
        .build(&events)?;

    #[cfg(windows)]
    let profile = Some(std::path::PathBuf::from(std::env::var_os("LOCALAPPDATA")
        .ok_or("Perfil local indisponível")?).join("Nexo").join("WebView"));
    #[cfg(target_os = "macos")]
    let profile = None;
    let mut context = WebContext::new(profile);
    let view = WebViewBuilder::new_with_web_context(&mut context)
        .with_url(HOME)
        .with_devtools(false)
        .with_navigation_handler(|url| allowed(&url))
        .with_new_window_req_handler(|_, _| NewWindowResponse::Deny)
        .with_download_started_handler(|_, _| false)
        .with_initialization_script("window.nexoDesktop = true;")
        .build(&window)?;
    events.run(move |event, _, control| {
        *control = ControlFlow::Wait;
        let _keep_alive = (&window, &context, &view);
        if let Event::WindowEvent {event, ..} = event {
            match event {
                WindowEvent::CloseRequested => *control = ControlFlow::Exit,
                WindowEvent::KeyboardInput {event, ..} if event.physical_key == tao::keyboard::KeyCode::F5
                    && event.state == tao::event::ElementState::Pressed => { let _ = view.reload(); },
                _ => {}
            }
        }
    });
}
