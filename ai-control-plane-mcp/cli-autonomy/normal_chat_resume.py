"""Interactive, local, non-elevated normal-chat fallback.

Default opens the exact locally allowed conversation and presents a copyable
message. Experimental --try-send uses only visible browser controls, no
cookies/tokens, internal APIs, output extraction, login automation or bypass.
Never retries an uncertain send; review ACK is separate.
"""
import argparse,json,os,time,webbrowser
from pathlib import Path
from normal_batches import Normal,chat_url

def exact_page(page,url):
    try:return chat_url(page.url)==url
    except ValueError:return False

def attempt(page,url,message,still_pending=lambda:True):
    """Return attempt state, never claim delivery from a button click."""
    if not still_pending() or not exact_page(page,url):return "UNCONFIRMED"
    # Fail closed for login, unavailable controls, existing draft, active turn,
    # ambiguous locator, or any UI change. No DOM reads of assistant outputs.
    composer=page.locator("#prompt-textarea")
    send=page.locator('button[data-testid="send-button"]')
    stop=page.locator('button[data-testid="stop-button"]')
    if composer.count()!=1 or not composer.is_visible() or not composer.is_editable():return "UNCONFIRMED"
    if stop.count() or composer.inner_text().strip():return "UNCONFIRMED"
    composer.fill(message)
    if not exact_page(page,url) or stop.count() or send.count()!=1 or not send.is_visible() or not send.is_enabled():return "UNCONFIRMED"
    if composer.inner_text().strip()!=message:return "UNCONFIRMED"
    # A network/UI failure after this call is ambiguous: do not repeat it.
    if not still_pending():return "UNCONFIRMED"
    send.click(timeout=3000)
    return "SEND_ATTEMPTED"

def remind(item):
    import tkinter as tk
    root=tk.Tk();root.title("ACP — lote finalizado")
    root.geometry("680x300")
    tk.Label(root,text="El lote terminó. Revisa el chat de origen.",wraplength=620).pack(padx=12,pady=12)
    text=tk.Text(root,height=7,wrap="word");text.pack(fill="both",expand=True,padx=12)
    text.insert("1.0",item["message"]);text.configure(state="disabled")
    def copy():
        root.clipboard_clear();root.clipboard_append(item["message"]);root.update()
    tk.Button(root,text="Copiar mensaje para enviar al chat",command=copy).pack(pady=6)
    tk.Button(root,text="Cerrar",command=root.destroy).pack(pady=4)
    root.mainloop()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--config",required=True);p.add_argument("--once",action="store_true")
    mode=p.add_mutually_exclusive_group();mode.add_argument("--try-send",action="store_true");mode.add_argument("--prepare-profile",action="store_true")
    p.add_argument("--profile",type=Path);a=p.parse_args()
    if not os.isatty(0):raise SystemExit("Local interactive terminal required")
    if os.name=="nt":
        import ctypes
        if ctypes.windll.shell32.IsUserAnAdmin():raise SystemExit("Run in normal user terminal, not elevated")
    elif os.geteuid()==0:raise SystemExit("Do not run browser as root")
    import bridge
    cfg=Path(a.config).resolve(strict=True)
    q=bridge.Queue(bridge.load(cfg));n=Normal(q)
    if a.try_send or a.prepare_profile:
        if not a.profile or not n.urls:raise SystemExit("Dedicated profile and locally allowlisted chats required")
        profile=a.profile.resolve(strict=True)
        if profile.name!="ACP-Chat-Resume-Profile" or profile.parent!=Path.home().resolve() or a.profile.is_symlink():raise SystemExit("Use dedicated ~/ACP-Chat-Resume-Profile only")
        from playwright.sync_api import sync_playwright
    if a.prepare_profile:
        with sync_playwright() as pw:
            browser=pw.chromium.launch_persistent_context(str(profile),headless=False)
            try:
                page=browser.pages[0] if browser.pages else browser.new_page()
                page.goto("https://chatgpt.com/",wait_until="domcontentloaded",timeout=30000)
                input("Sign in manually in this dedicated browser; then press Enter here to close it. ")
            finally:browser.close()
        return
    if a.try_send:
        if a.once:raise SystemExit("Keep the companion running; --once would close the browser during continuation")
        if input("Experimental visible one-attempt send; type ENABLE_ACP_CHAT_SEND: ")!="ENABLE_ACP_CHAT_SEND":raise SystemExit("Not enabled")
    def loop(browser=None):
        while True:
            if bridge.immutable_config(bridge.load(cfg))!=bridge.immutable_config(q.c):raise SystemExit("Policy changed; restart locally")
            n.tick();item=n.claim_browser()
            if item:
                state="FAILED"
                try:
                    if not n.browser_pending(item["batch_id"]):
                        n.browser_finish(item["batch_id"],"UNCONFIRMED")
                        if a.once:return
                        continue
                    if browser is None:
                        state="OPENED" if webbrowser.open(item["url"],new=2) else "FAILED"
                        n.browser_finish(item["batch_id"],state)
                        remind(item)
                    else:
                        state="UNCONFIRMED"
                        # Keep this visible browser alive throughout the companion,
                        # so a send does not immediately destroy the ongoing turn.
                        pages=[p for p in browser.pages if exact_page(p,item["url"])]
                        if len(pages)<=1:
                            page=pages[0] if pages else browser.new_page()
                            if not pages:page.goto(item["url"],wait_until="domcontentloaded",timeout=15000)
                            page.locator("#prompt-textarea").wait_for(state="visible",timeout=10000)
                            state=attempt(page,item["url"],item["message"],lambda:n.browser_pending(item["batch_id"]))
                        n.browser_finish(item["batch_id"],state)
                except Exception:
                    n.browser_finish(item["batch_id"],state)
                print("ACP_BATCH_REMINDER",item["batch_id"],state,flush=True)
            if a.once:return
            if browser is None:time.sleep(2)
            else:
                if not browser.pages:raise SystemExit("Dedicated browser closed; restart locally if desired")
                browser.pages[0].wait_for_timeout(2000)
    try:
        if a.try_send:
            with sync_playwright() as pw:
                browser=pw.chromium.launch_persistent_context(str(profile),headless=False)
                try:loop(browser)
                finally:browser.close()
        else:loop()
    except KeyboardInterrupt:return
if __name__=="__main__":main()
