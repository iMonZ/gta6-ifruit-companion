//! The legacy source kit has no VISE GameUI host to own a private display.
//! It still pairs over TLS for the existing forward companion.
use axum::{extract::Request, http::StatusCode, middleware::Next, response::Response};

pub(crate) fn active() -> bool {
    false
}
pub(super) fn clear() {}
pub(super) async fn pending() -> &'static str {
    "0"
}
pub(super) async fn receive() -> StatusCode {
    StatusCode::NOT_IMPLEMENTED
}
pub(super) async fn block_input(req: Request, next: Next) -> Response {
    next.run(req).await
}
