"""PDF -> 웹 이북(플립북) 변환 엔진.

GUI(ebook_maker.py)와 명령줄 양쪽에서 사용합니다.
외부 프로그램 없이 PyMuPDF(fitz) 또는 pypdfium2와 Pillow만 사용합니다.
"""
import html
import json
import os
import re
import shutil
import sys

from PIL import Image

# PDF 엔진: PyMuPDF를 먼저 쓰고, 설치가 안 됐거나 Windows 보안(스마트 앱 컨트롤)이
# DLL을 막으면 pypdfium2로 대신합니다.
fitz = None
pdfium = None
try:
    import pymupdf as fitz  # PyMuPDF
except Exception:
    try:
        import fitz
        fitz.open  # 예전 버전 확인
    except Exception:
        fitz = None
if fitz is None:
    import pypdfium2 as pdfium


class _PdfiumPage:
    def __init__(self, page):
        self._p = page
        w, h = page.get_size()

        class _R:
            pass
        self.rect = _R()
        self.rect.width, self.rect.height = w, h

    def render_width(self, width):
        img = self._p.render(scale=width / self.rect.width).to_pil()
        return img.convert("RGB") if img.mode != "RGB" else img

    def get_text(self, _kind="text"):
        tp = self._p.get_textpage()
        try:
            return tp.get_text_range().replace("\r\n", "\n")
        finally:
            tp.close()


class _PdfiumDoc:
    def __init__(self, path):
        self.needs_pass = False
        try:
            self._d = pdfium.PdfDocument(path)
        except pdfium.PdfiumError as e:
            if "password" in str(e).lower():
                self.needs_pass = True
                self._d = None
                return
            raise
        self.page_count = len(self._d)
        md = self._d.get_metadata_dict()
        self.metadata = {"title": md.get("Title", "")}

    def __getitem__(self, i):
        return _PdfiumPage(self._d[i])

    def get_toc(self, simple=True):
        out = []
        for it in self._d.get_toc():
            if it.page_index is None:
                continue
            out.append([it.level + 1, it.get_title(), it.page_index + 1])
        return out

    def close(self):
        if self._d is not None:
            self._d.close()


def _open_pdf(path):
    return fitz.open(path) if fitz is not None else _PdfiumDoc(path)


def _render_page(page, width):
    if fitz is None:
        return page.render_width(width)
    zoom = width / page.rect.width
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def resource_dir():
    """뷰어 템플릿 폴더 위치 (PyInstaller로 묶였을 때도 동작)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "viewer")


class Cancelled(Exception):
    pass


# ---------------------------------------------------------------- PDF 정보
def read_pdf_info(pdf_path):
    """페이지 수, 첫 페이지 크기, 메타 제목, 책갈피 기반 목차를 돌려줍니다."""
    doc = _open_pdf(pdf_path)
    try:
        if doc.needs_pass:
            raise ValueError("암호가 걸린 PDF는 변환할 수 없습니다.")
        r = doc[0].rect
        meta_title = (doc.metadata or {}).get("title") or ""
        return {
            "pages": doc.page_count,
            "width": r.width,
            "height": r.height,
            "meta_title": meta_title.strip(),
            "toc": toc_from_bookmarks(doc),
        }
    finally:
        doc.close()


def toc_from_bookmarks(doc):
    """PDF 책갈피를 2단계 목차 [{title, page, children:[...]}] 로 바꿉니다."""
    items = []
    for level, title, page, *_ in doc.get_toc(simple=True):
        title = (title or "").strip()
        if not title or page < 1:
            continue
        node = {"title": title, "page": int(page)}
        if level <= 1 or not items:
            items.append(node)
        else:
            items[-1].setdefault("children", []).append(node)
    return items


# ---------------------------------------------------------------- 설정 파일
def js_string(s):
    return json.dumps(s or "", ensure_ascii=False)


def toc_to_js(toc, indent="    "):
    lines = []
    for i, it in enumerate(toc):
        comma = "," if i < len(toc) - 1 else ""
        kids = it.get("children") or []
        head = "%s{ title: %s, page: %d" % (indent, js_string(it["title"]), int(it["page"]))
        if kids:
            lines.append(head + ", children: [")
            lines.append(toc_to_js(kids, indent + "  "))
            lines.append("%s]}%s" % (indent, comma))
        else:
            lines.append(head + " }" + comma)
    return "\n".join(lines)


def make_config_js(opts, total, pw, ph):
    return """// 이북 설정: 이 파일만 고치면 제목, 페이지 수, 목차, 버튼을 바꿀 수 있습니다.
window.BOOK_CONFIG = {
  title: %s,
  description: %s,
  totalPages: %d,
  pageWidth: %d,
  pageHeight: %d,
  pagePath: "files/pages/",   // 1.jpg, 2.jpg ...
  thumbPath: "files/thumb/",
  homeUrl: %s,
  downloadUrl: %s,            // PDF 다운로드를 허용하려면 PDF 경로를 넣으세요 (예: "files/book.pdf")
  autoPlaySeconds: %d,
  flipSound: %s,
  flipSoundFile: %s,  // 넘김 소리 파일 (비우면 기본 합성 소리)
  bgColor: %s,  // 배경색 (예: "#2d4258", 비우면 기본 배경)
  bgStyle: %s,  // "gradient"(가운데 밝게) 또는 "solid"(단색)
  spineShadow: %d,  // 책 가운데 회색 음영 진하기(%%), 0이면 없음
  toc: [
%s
  ]
};
""" % (
        js_string(opts["title"]),
        js_string(opts.get("description", "")),
        total, pw, ph,
        js_string(opts.get("home_url", "")),
        js_string("files/book.pdf" if opts.get("allow_download") else ""),
        int(opts.get("autoplay", 4)),
        "true" if opts.get("flip_sound", True) else "false",
        js_string(opts.get("_sound_rel", "")),
        js_string(opts.get("bg_color", "")),
        js_string(opts.get("bg_style", "gradient")),
        int(opts.get("spine_shadow", 21)),
        toc_to_js(opts.get("toc") or []),
    )


def make_index_html(opts):
    tpl = open(os.path.join(resource_dir(), "index.template.html"), encoding="utf-8").read()
    title = html.escape(opts["title"], quote=True)
    desc = html.escape(opts.get("description", ""), quote=True)
    meta = title + (" - " + desc if desc else "")
    return (tpl.replace("{{TITLE}}", title).replace("{{META_DESC}}", meta)
            .replace("{{DESC}}", desc))


GUIDE = """{title} 웹 이북

[보는 방법]
- index.html 을 더블클릭하면 브라우저에서 바로 열립니다 (인터넷 연결 불필요).
- 웹에 올릴 때는 이 폴더 전체를 웹서버에 그대로 올리고 index.html 주소로 접속하면 됩니다.
- 특정 페이지 바로가기 주소: index.html#p=10

[기능]
- 페이지 넘김 효과 (PC는 양면, 휴대폰은 한 면), 마우스로 모서리를 끌어 넘기기
- 목차 / 썸네일 / 본문 검색 (왼쪽 패널)
- 확대 보기 (확대 버튼 또는 페이지 더블클릭, 마우스 휠·드래그·두 손가락 확대)
- 자동 넘기기, 넘김 소리 켜기/끄기, 전체 화면, 공유(링크 복사, 이메일, 페이스북, X)
- 키보드: ← → 페이지 이동, Home/End 처음/끝, Esc 닫기

[폴더 구성]
- index.html        이북 첫 화면
- config.js         제목, 목차, 홈페이지 주소, PDF 다운로드 여부 설정
- files/pages       페이지 이미지 ({width}px 폭)
- files/thumb       썸네일 이미지
- files/text        페이지별 추출 텍스트 (검색용 원본)
- js, css           뷰어 프로그램 (페이지 넘김: StPageFlip, MIT 라이선스)

이 폴더는 '이북 제작 프로그램'으로 만들었습니다.
"""


# ---------------------------------------------------------------- 변환
def _clean_text(t):
    return re.sub(r"\s+", " ", t or "").strip()


def build_ebook(pdf_path, out_dir, opts, progress=None, log=None, cancel=None):
    """PDF를 웹 이북 폴더로 변환합니다.

    opts: title, description, home_url, allow_download, toc, width(px),
          quality(JPEG), thumb_width, autoplay, flip_sound,
          sound_file(넘김 소리 파일 경로), bg_color("#rrggbb"), bg_style("gradient"|"solid"),
          spine_shadow(가운데 음영 %, 기본 21)
    progress(done, total), log(msg), cancel() -> True면 중단
    """
    progress = progress or (lambda d, t: None)
    log = log or (lambda m: None)
    cancel = cancel or (lambda: False)

    width = int(opts.get("width", 1800))
    quality = int(opts.get("quality", 85))
    thumb_w = int(opts.get("thumb_width", 240))

    doc = _open_pdf(pdf_path)
    if doc.needs_pass:
        doc.close()
        raise ValueError("암호가 걸린 PDF는 변환할 수 없습니다.")
    total = doc.page_count

    pages_dir = os.path.join(out_dir, "files", "pages")
    thumb_dir = os.path.join(out_dir, "files", "thumb")
    text_dir = os.path.join(out_dir, "files", "text")
    for d in (pages_dir, thumb_dir, text_dir, os.path.join(out_dir, "js"), os.path.join(out_dir, "css")):
        os.makedirs(d, exist_ok=True)

    log("총 %d쪽을 변환합니다. (페이지 폭 %dpx)" % (total, width))
    texts = []
    pw = ph = None
    empty_text = 0
    try:
        for i in range(total):
            if cancel():
                raise Cancelled()
            page = doc[i]
            img = _render_page(page, width)
            if img.width != width:  # 반올림 오차 보정
                img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
            if pw is None:
                pw, ph = img.width, img.height
            img.save(os.path.join(pages_dir, "%d.jpg" % (i + 1)), "JPEG",
                     quality=quality, optimize=True, progressive=True)
            th = img.resize((thumb_w, round(img.height * thumb_w / img.width)), Image.LANCZOS)
            th.save(os.path.join(thumb_dir, "%d.jpg" % (i + 1)), "JPEG", quality=82)
            if i == 0:
                shot = img.resize((600, round(img.height * 600 / img.width)), Image.LANCZOS)
                shot.save(os.path.join(out_dir, "shot.jpg"), "JPEG", quality=85)

            raw = page.get_text("text")
            with open(os.path.join(text_dir, "%d.txt" % (i + 1)), "w", encoding="utf-8") as f:
                f.write(raw)
            t = _clean_text(raw)
            if not t:
                empty_text += 1
            texts.append(t)
            progress(i + 1, total)
            if (i + 1) % 10 == 0 or i + 1 == total:
                log("  %d / %d 쪽 완료" % (i + 1, total))
    finally:
        doc.close()

    with open(os.path.join(out_dir, "js", "search_data.js"), "w", encoding="utf-8") as f:
        f.write("window.BOOK_TEXT=" + json.dumps(texts, ensure_ascii=False) + ";\n")
    if empty_text == total:
        log("※ 이 PDF에는 글자 정보가 없어(스캔 이미지) 본문 검색은 동작하지 않습니다.")
    elif empty_text:
        log("※ 글자 정보가 없는 페이지 %d쪽은 검색되지 않습니다." % empty_text)

    # 뷰어 파일 복사
    src = resource_dir()
    shutil.copyfile(os.path.join(src, "js", "viewer.js"), os.path.join(out_dir, "js", "viewer.js"))
    shutil.copyfile(os.path.join(src, "js", "page-flip.browser.js"),
                    os.path.join(out_dir, "js", "page-flip.browser.js"))
    shutil.copyfile(os.path.join(src, "css", "viewer.css"), os.path.join(out_dir, "css", "viewer.css"))

    # 넘김 소리 파일
    files_dir = os.path.join(out_dir, "files")
    for name in os.listdir(files_dir):
        if name.startswith("flip.") and os.path.isfile(os.path.join(files_dir, name)):
            os.remove(os.path.join(files_dir, name))
    opts = dict(opts, _sound_rel="")
    snd = opts.get("sound_file") or ""
    if snd:
        if os.path.isfile(snd):
            ext = os.path.splitext(snd)[1].lower() or ".mp3"
            shutil.copyfile(snd, os.path.join(files_dir, "flip" + ext))
            opts["_sound_rel"] = "files/flip" + ext
            log("넘김 소리 파일을 넣었습니다: " + os.path.basename(snd))
        else:
            log("※ 넘김 소리 파일을 찾을 수 없어 기본 소리를 씁니다: " + snd)

    book_pdf = os.path.join(out_dir, "files", "book.pdf")
    if opts.get("allow_download"):
        shutil.copyfile(pdf_path, book_pdf)
        log("PDF 다운로드용 사본을 넣었습니다: files/book.pdf")
    elif os.path.exists(book_pdf):
        os.remove(book_pdf)

    # 이전 변환에서 남은 여분 페이지 정리
    for d in (pages_dir, thumb_dir):
        for name in os.listdir(d):
            m = re.fullmatch(r"(\d+)\.jpg", name)
            if m and int(m.group(1)) > total:
                os.remove(os.path.join(d, name))
    for name in os.listdir(text_dir):
        m = re.fullmatch(r"(\d+)\.txt", name)
        if m and int(m.group(1)) > total:
            os.remove(os.path.join(text_dir, name))

    with open(os.path.join(out_dir, "config.js"), "w", encoding="utf-8") as f:
        f.write(make_config_js(opts, total, pw, ph))
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(make_index_html(opts))
    with open(os.path.join(out_dir, "사용안내.txt"), "w", encoding="utf-8") as f:
        f.write(GUIDE.format(title=opts["title"], width=width))
    with open(os.path.join(out_dir, "ebook_project.json"), "w", encoding="utf-8") as f:
        json.dump({k: v for k, v in dict(opts, source_pdf=os.path.abspath(pdf_path)).items()
                   if not k.startswith("_")}, f, ensure_ascii=False, indent=2)

    log("완료: " + out_dir)
    return out_dir


# ---------------------------------------------------------------- 깃허브 목록
def publish_to_repo(book_dir, repo_dir, subfolder, title, log=None):
    """이북 폴더를 ebooks 저장소의 하위 폴더로 복사하고 목록 페이지(index.html)를 갱신합니다."""
    log = log or (lambda m: None)
    subfolder = subfolder.strip().strip("/\\")
    if not subfolder or re.search(r'[\\/:*?"<>|]', subfolder):
        raise ValueError("저장소 하위 폴더 이름이 올바르지 않습니다.")
    dest = os.path.join(repo_dir, subfolder)
    if os.path.abspath(dest) == os.path.abspath(book_dir):
        raise ValueError("출력 폴더와 저장소 폴더가 같습니다.")
    if os.path.isdir(dest):
        shutil.rmtree(dest)
    shutil.copytree(book_dir, dest, ignore=shutil.ignore_patterns("ebook_project.json"))
    log("저장소에 복사했습니다: " + dest)

    index = os.path.join(repo_dir, "index.html")
    esc = html.escape(title, quote=True)
    entry = '<a href="%s/"><img src="%s/shot.jpg" alt="%s 표지"><p>%s</p></a>' % (subfolder, subfolder, esc, esc)
    if os.path.exists(index):
        s = open(index, encoding="utf-8").read()
        pat = re.compile(r'<a href="%s/">.*?</a>' % re.escape(subfolder), re.S)
        if pat.search(s):
            s = pat.sub(lambda m: entry, s, count=1)
        elif '<div class="grid">' in s:
            s = s.replace('<div class="grid">', '<div class="grid">\n' + entry, 1)
        else:
            s = s.replace("</body>", entry + "\n</body>", 1)
    else:
        s = LIST_PAGE.replace("{{ENTRIES}}", entry)
    with open(index, "w", encoding="utf-8") as f:
        f.write(s)
    nojekyll = os.path.join(repo_dir, ".nojekyll")
    if not os.path.exists(nojekyll):
        open(nojekyll, "w").close()
    log("목록 페이지를 갱신했습니다: " + index)
    return dest


LIST_PAGE = """<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>웹 이북 모음</title>
<style>body{margin:0;font-family:"Malgun Gothic","Apple SD Gothic Neo","Noto Sans KR",sans-serif;background:#1c2a39;color:#fff}main{max-width:960px;margin:0 auto;padding:40px 20px}h1{font-size:24px}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:24px}a{color:#fff;text-decoration:none}a img{width:100%;border-radius:4px;box-shadow:0 6px 20px rgba(0,0,0,.5)}a p{margin:10px 0 0;font-size:15px}</style></head>
<body><main><h1>웹 이북 모음</h1><div class="grid">
{{ENTRIES}}
</div></main></body></html>
"""


if __name__ == "__main__":
    # 명령줄 사용: python builder.py 입력.pdf 출력폴더 "제목"
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) < 4:
        print('사용법: python builder.py 입력.pdf 출력폴더 "제목"')
        sys.exit(1)
    info = read_pdf_info(sys.argv[1])
    build_ebook(sys.argv[1], sys.argv[2], {"title": sys.argv[3], "toc": info["toc"]},
                progress=lambda d, t: None, log=print)
