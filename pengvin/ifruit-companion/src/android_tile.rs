//! A stock PengVIn phone app. Private pixels are painted only from the
//! companion's script tick, after it has retired both forward watchers.
#[path = "android_icon.rs"]
mod android_icon;
use crate::{RGBA_BYTES, server::reverse};
use android_icon::{SIDE, icon};
use pengvin_mod::{
    Host, LogLevel,
    phone::{App, Listing, PRESS_ACCEPT, PRESS_BACK},
};
use std::sync::{Arc, Mutex};

pub(super) struct Tile {
    id: u32,
    app: Arc<Android>,
}

struct Android {
    host: Host,
    session: Mutex<Option<Session>>,
}

struct Session {
    owner: u64,
    painted: u64,
}

impl Session {
    // A frame belongs to one opening. The first accepted frame also
    // separates choosing the tile from an explicit request to pair.
    fn accept(&self, key: u32, again: bool) -> bool {
        self.owner != 0 && self.painted != 0 && key == PRESS_ACCEPT && !again
    }

    fn draw(
        &mut self,
        owns_screen: bool,
        frame: impl FnOnce(u64, u64) -> Option<(u64, Arc<[u8]>)>,
        paint: impl FnOnce(&[u8]) -> bool,
    ) -> bool {
        if !owns_screen || self.owner == 0 {
            return false;
        }
        let Some((revision, rgba)) = frame(self.owner, self.painted) else {
            return true;
        };
        if revision == 0 || rgba.len() != RGBA_BYTES || !paint(&rgba) {
            return false;
        }
        self.painted = revision;
        true
    }
}

impl Android {
    fn end(&self) {
        let old = self
            .session
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .take();
        if let Some(session) = old {
            if session.owner != 0 {
                reverse::close(session.owner);
            }
            self.host.log(LogLevel::Info, "iFruit Android tile closed");
        }
    }
}

impl App for Android {
    fn opened(&self) {
        self.end();
        *self.session.lock().unwrap_or_else(|e| e.into_inner()) = Some(Session {
            owner: reverse::open(),
            painted: 0,
        });
        self.host.log(LogLevel::Info, "iFruit Android tile opened");
    }

    fn press(&self, key: u32, again: bool) -> bool {
        // Back belongs to PengVIn. No keys are sent through to Android.
        if let Some(session) = self
            .session
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .as_ref()
            && session.accept(key, again)
            && self.host.input().window_focused()
        {
            reverse::setup(session.owner);
        }
        key != PRESS_BACK
    }

    fn closed(&self, _why: u32) {
        // Includes stow, loss of display ownership, pause and incoming calls.
        self.end();
    }
}

impl Tile {
    pub(super) fn install(host: Host) -> Option<Self> {
        let app = Arc::new(Android {
            host,
            session: Mutex::new(None),
        });
        let icon = icon();
        let listing = Listing {
            key: "android",
            name: "Android",
            icon: Some((SIDE, SIDE, &icon)),
            ..Listing::default()
        };
        let Some(id) = host.phone().add(&listing, Arc::clone(&app)) else {
            host.log(
                LogLevel::Warn,
                "iFruit Android tile unavailable on this host",
            );
            return None;
        };
        host.log(
            LogLevel::Info,
            &format!("iFruit Android tile registered id={id}"),
        );
        Some(Self { id, app })
    }

    // The host can change ownership before delivering opened/closed.
    // Never resume forward video in that gap.
    pub(super) fn private(&self, open: u32) -> bool {
        open == self.id
            || self
                .app
                .session
                .lock()
                .unwrap_or_else(|e| e.into_inner())
                .is_some()
    }

    pub(super) fn paint(&self, open: u32, visible: bool) {
        let phone = self.app.host.phone();
        let ok = {
            let mut guard = self.app.session.lock().unwrap_or_else(|e| e.into_inner());
            let Some(session) = guard.as_mut() else {
                return;
            };
            session.draw(
                open == self.id && visible && reverse::active(),
                reverse::frame,
                |rgba| phone.paint(self.id, rgba),
            )
        };
        if !ok {
            // A failed upload must never leave an old private picture on
            // screen. close() is scoped to this tile, even across a handoff.
            phone.close(self.id);
            self.app.end();
        }
    }

    pub(super) fn remove(&self) {
        self.app.host.phone().remove(self.id);
        self.app.end();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn android_tile_needs_a_new_physical_accept_after_the_first_paint() {
        let mut page = Session {
            owner: 19,
            painted: 0,
        };
        assert!(!page.accept(PRESS_ACCEPT, false));
        let rgba: Arc<[u8]> = vec![91; RGBA_BYTES].into();
        assert!(page.draw(
            true,
            |owner, after| {
                assert_eq!((owner, after), (19, 0));
                Some((7, rgba.clone()))
            },
            |pixels| pixels == rgba.as_ref()
        ));
        assert!(page.accept(PRESS_ACCEPT, false));
        assert!(!page.accept(PRESS_ACCEPT, true));
        assert!(!page.accept(PRESS_BACK, false));
        assert!(page.draw(
            true,
            |owner, after| {
                assert_eq!((owner, after), (19, 7));
                None
            },
            |_| panic!("unmodified picture must not be uploaded again")
        ));
    }

    #[test]
    fn android_tile_closes_on_owner_loss_invalid_frame_or_failed_upload() {
        let mut page = Session {
            owner: 55,
            painted: 8,
        };
        assert!(!page.draw(false, |_, _| panic!("lost screen"), |_| unreachable!()));
        assert!(!page.draw(true, |_, _| Some((9, Arc::from([1u8]))), |_| unreachable!()));
        assert!(!page.draw(
            true,
            |_, _| Some((9, vec![1; RGBA_BYTES].into())),
            |_| false
        ));
        assert_eq!(page.painted, 8);
        page.owner = 0;
        assert!(!page.accept(PRESS_ACCEPT, false));
        assert!(!page.draw(true, |_, _| panic!("no session"), |_| unreachable!()));
    }
}
