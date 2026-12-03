from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
from capture import launch_browser

def test_studio(tmp_path):
    image=tmp_path/'input.png';Image.new('RGB',(200,300),'red').save(image)
    with sync_playwright() as p:
        browser=launch_browser(p); page=browser.new_page()
        page.set_content(Path('editor.html').read_text().replace('<script src="editor.js"></script>',''))
        page.add_script_tag(content=Path('editor.js').read_text());page.locator('#file').set_input_files(str(image));page.wait_for_function('document.querySelector("canvas").height===300')
        canvas=page.locator('canvas'); box=canvas.bounding_box(); x,y=box['x'],box['y']
        page.mouse.move(x+10,y+10);page.mouse.down();page.mouse.move(x+110,y+110);page.mouse.up();assert canvas.evaluate('c=>[c.width,c.height]')==[100,100]
        page.locator('#undo').click();assert canvas.evaluate('c=>[c.width,c.height]')==[200,300]
        page.locator('[data-mode=redact]').click();page.mouse.move(x+10,y+10);page.mouse.down();page.mouse.move(x+50,y+50);page.mouse.up();assert canvas.evaluate('c=>Array.from(c.getContext("2d").getImageData(20,20,1,1).data)')==[0,0,0,255]
        with page.expect_download() as d:page.locator('#save').click()
        with Image.open(d.value.path()) as im:assert im.size==(200,300);assert im.getpixel((20,20))[:3]==(0,0,0)
        browser.close()
