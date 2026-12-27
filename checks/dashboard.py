# Cyberstorm007 | github.com/Cyberstorm007
from playwright.sync_api import sync_playwright
import subprocess
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome')
    page=browser.new_page()
    errors=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    proc=subprocess.Popen(['spring-coordinator','dashboard','--sample'],stdout=subprocess.PIPE,text=True)
    try:
        for url in ['file:///tmp/sc-preview.html',proc.stdout.readline().strip()]:
            page.goto(url)
            page.set_viewport_size({'width':1200,'height':850})
            assert page.locator('tbody tr').count()==6,errors
            page.locator('button.blocked').click()
            assert page.locator('tbody tr').count()==3
            page.locator('#search').fill('publish')
            assert page.locator('tbody tr').count()==1
            page.locator('summary').click()
            page.locator('#reset').click()
            page.locator('#sort').select_option("attempts")
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            if url.startswith('http'):
                page.wait_for_function("document.querySelector('#mode').textContent.includes(':')",timeout=7000)
            print('OK',url[:4])
        assert not errors, errors
    finally:
        proc.terminate()
        browser.close()
