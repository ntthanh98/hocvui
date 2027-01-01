#!/usr/bin/env python3
"""Kiểm thử hồi quy end-to-end cho Bé Học Nhân Chia (index.html).

Chạy toàn bộ:
    python tests/test_hocvui.py

Chạy một vài test theo tên:
    python tests/test_hocvui.py unlock mic reset

Yêu cầu:
    Python 3.10+
    pip install playwright
    python -m playwright install chromium
    Node.js 18+ (chỉ dùng để kiểm tra cú pháp JS tĩnh trong test_static_html_js_integrity)
"""
import functools
import http.server
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8', errors='replace')

ROOT = Path(__file__).resolve().parent.parent
PROGRESS_KEY = 'be_hoc_nhan_chia_progress_v1'
BASE_URL = None
ORIGIN = None

FAKE_SPEECH = """
window.__nextTranscript = '';
window.SpeechRecognition = function () {
  var self = this;
  this.lang = '';
  this.interimResults = false;
  this.maxAlternatives = 1;
  this.start = function () {
    setTimeout(function () {
      if (typeof self.onresult === 'function') {
        self.onresult({ results: [[{ transcript: window.__nextTranscript }]] });
      }
    }, 25);
  };
  this.stop = function () {};
  this.abort = function () {};
};
window.webkitSpeechRecognition = window.SpeechRecognition;
"""


# --------------------------------------------------------------------------
# Server + dữ liệu mẫu
# --------------------------------------------------------------------------
class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        if self.path == '/favicon.ico':
            self.send_response(204)
            self.end_headers()
            return
        super().do_GET()


def start_server():
    handler = functools.partial(QuietHandler, directory=str(ROOT))
    httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def default_progress():
    tables = {}
    for n in range(2, 10):
        tables[f'mul_{n}'] = {'attempts': 0, 'correct': 0}
        tables[f'div_{n}'] = {'attempts': 0, 'correct': 0}
    return {
        'kidName': 'Bin',
        'totalStars': 0,
        'walletStars': 0,
        'totalAnswered': 0,
        'lastStudyDate': None,
        'dayStreak': 0,
        'tables': tables,
        'wrongPool': {},
        'unlockMode': 'paired',
        'passedTables': {},
        'addSubStats': {'attempts': 0, 'correct': 0},
        'pet': {
            'adopted': False,
            'species': 'bear',
            'name': '',
            'xp': 0,
            'hunger': 80,
            'energy': 85,
            'sleeping': False,
            'lastUpdatedAt': int(time.time() * 1000),
            'items': {'plant': False, 'ball': False, 'lamp': False, 'bed': False},
        },
    }


def all_passed():
    return {f'{op}_{n}': True for op in ('mul', 'div') for n in range(2, 10)}


# --------------------------------------------------------------------------
# Tiện ích thao tác trang
# --------------------------------------------------------------------------
def load(page, progress=None):
    page.goto(BASE_URL, wait_until='load')
    if progress is not None:
        page.evaluate('([k, v]) => localStorage.setItem(k, JSON.stringify(v))', [PROGRESS_KEY, progress])
        page.reload(wait_until='load')


def progress_of(page):
    raw = page.evaluate('k => localStorage.getItem(k)', PROGRESS_KEY)
    return json.loads(raw) if raw else None


def pet_snapshot(page):
    """Đọc đồng thời localStorage và số năng lượng đang hiển thị (tránh lệch do timer chạy giữa chừng)."""
    return page.evaluate(
        """k => {
          const pr = JSON.parse(localStorage.getItem(k));
          return {
            last: pr.pet.lastUpdatedAt,
            storedEnergy: pr.pet.energy,
            shownEnergy: parseInt(document.getElementById('txt-energy').textContent, 10),
            pet: pr.pet,
          };
        }""",
        PROGRESS_KEY,
    )


def enter_app(page, name='Bin'):
    page.wait_for_selector('#welcome-screen:not(.hidden)')
    if page.locator('#welcome-continue-btn').is_visible():
        page.click('#welcome-continue-btn')
    else:
        page.fill('#kid-name-input', name)
        page.click('#welcome-start-btn')
    page.wait_for_selector('#app-main:not(.hidden)')


def go_tab(page, tab):
    page.click(f'#nav-{tab}')
    page.wait_for_selector(f'#view-{tab}:not(.hidden)')


# ---- Quiz nhân/chia ----
def quiz_total(page):
    text = page.inner_text('#quiz-progress-text')
    m = re.search(r'/(\d+)', text)
    assert m, f'Không đọc được tổng số câu từ {text!r}'
    return int(m.group(1))


def current_question(page):
    a = int(page.inner_text('#q-a'))
    sym = page.inner_text('#q-sym').strip()
    b = int(page.inner_text('#q-b'))
    return a, sym, b


def answer_value(a, sym, b):
    return a * b if sym == '×' else a // b


def answer_quiz(page, want_correct=True):
    a, sym, b = current_question(page)
    ans = answer_value(a, sym, b)
    vals = page.eval_on_selector_all('#choice-area .choice-btn', 'els => els.map(e => Number(e.dataset.val))')
    assert len(vals) == 4 and len(set(vals)) == 4, f'Đáp án không hợp lệ: {vals}'
    assert ans in vals, f'Thiếu đáp án đúng {ans} trong {vals} cho {a}{sym}{b}'
    pick = ans if want_correct else next(v for v in vals if v != ans)
    page.click(f'#choice-area .choice-btn[data-val="{pick}"]')
    page.wait_for_selector('#feedback-box:not(.hidden)')
    shown = page.inner_text('#q-blank').strip()
    assert shown == str(ans), f'Ô đáp án hiển thị {shown!r}, mong đợi {ans!r}'
    return {'a': a, 'sym': sym, 'b': b, 'ans': ans, 'correct': pick == ans}


def run_quiz(page, correct_flags):
    seen = []
    total = quiz_total(page)
    assert len(correct_flags) == total, f'Quiz có {total} câu nhưng kế hoạch có {len(correct_flags)}'
    for i, want in enumerate(correct_flags):
        seen.append(answer_quiz(page, want))
        page.click('#next-question-btn')
        if i < total - 1:
            page.wait_for_selector('#feedback-box', state='hidden')
    page.wait_for_selector('#quiz-result:not(.hidden)')
    return seen


# ---- Cộng/trừ ----
def addsub_total(page):
    text = page.inner_text('#as-progress-text')
    m = re.search(r'/(\d+)', text)
    assert m, f'Không đọc được tổng số câu từ {text!r}'
    return int(m.group(1))


def addsub_question(page):
    return (
        int(page.inner_text('#as-top')),
        page.inner_text('#as-op-sym').strip(),
        int(page.inner_text('#as-bot')),
    )


def viet_number(n):
    """Đọc số 0..99 bằng chữ tiếng Việt (đủ biến thể mốt/tư/lăm để thử parser)."""
    digits = ['không', 'một', 'hai', 'ba', 'bốn', 'năm', 'sáu', 'bảy', 'tám', 'chín']
    if n < 10:
        return digits[n]
    tens, ones = divmod(n, 10)
    if tens == 1:
        return 'mười' if ones == 0 else ('mười lăm' if ones == 5 else 'mười ' + digits[ones])
    prefix = digits[tens] + ' mươi'
    if ones == 0:
        return prefix
    if ones == 1:
        return prefix + ' mốt'
    if ones == 4:
        return prefix + ' tư'
    if ones == 5:
        return prefix + ' lăm'
    return prefix + ' ' + digits[ones]


TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------
@test
def test_boot_welcome_navigation_and_persistence(page, ctx):
    load(page)
    assert page.locator('#welcome-form').is_visible()
    page.click('#welcome-start-btn')
    assert page.locator('#kid-name-error').is_visible()
    page.fill('#kid-name-input', 'Bin')
    assert page.locator('#kid-name-error').is_hidden()
    page.click('#welcome-start-btn')
    page.wait_for_selector('#app-main:not(.hidden)')
    assert page.inner_text('#header-stars').strip() == '0'
    for tab in ('div', 'addsub', 'quiz', 'pet', 'mul'):
        go_tab(page, tab)
    page.click('#open-progress-btn')
    page.wait_for_selector('#progress-modal:not(.hidden)')
    assert 'Bin' in page.inner_text('#progress-modal-title')
    page.click('#close-progress-btn')
    page.wait_for_selector('#progress-modal', state='hidden')
    page.click('#open-guide-btn')
    page.wait_for_selector('#guide-modal:not(.hidden)')
    page.click('#guide-tab-teach')
    assert page.locator('#guide-content-teach').is_visible()
    assert page.locator('#guide-content-use').is_hidden()
    page.click('#close-guide-btn')
    page.wait_for_selector('#guide-modal', state='hidden')
    # Quay lại: nhớ tên
    page.reload(wait_until='load')
    assert page.locator('#welcome-return').is_visible()
    assert 'Bin' in page.inner_text('#welcome-saved-name')


@test
def test_offline_self_contained(page, ctx):
    external = []

    def handler(route, request):
        if request.url.startswith(ORIGIN + '/') or request.url.startswith('data:'):
            route.continue_()
        else:
            external.append(request.url)
            route.abort()

    ctx.route('**/*', handler)
    load(page)
    assert external == [], f'Trang vẫn tải tài nguyên ngoài: {external[:5]}'
    assert page.evaluate('typeof window.confetti') == 'function', 'canvas-confetti chưa được nhúng sẵn'
    assert page.locator('#app-header').evaluate('el => getComputedStyle(el).display') == 'none'
    assert page.locator('#welcome-screen').evaluate('el => getComputedStyle(el).display') != 'none'
    card_bg = page.locator('#welcome-screen .bg-white').first.evaluate('el => getComputedStyle(el).backgroundColor')
    assert card_bg == 'rgb(255, 255, 255)', f'Tailwind chưa có tác dụng offline: bg-white = {card_bg!r}'
    enter_app(page)
    assert page.evaluate("getComputedStyle(document.getElementById('app-header')).display") != 'none'
    go_tab(page, 'quiz')
    assert page.locator('#quiz-setup').is_visible()


@test
def test_quiz_both_mode_respects_locks(page, ctx):
    load(page, default_progress())
    enter_app(page)
    go_tab(page, 'quiz')
    assert 'bg-orange-50' in (page.get_attribute('.op-btn[data-op="both"]', 'class') or '')
    page.click('#start-quiz-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')
    seen = run_quiz(page, [True] * 10)
    for q in seen:
        assert q['sym'] == '×', f'Câu hỏi bảng chia xuất hiện khi chưa mở khóa: {q}'
        assert q['a'] == 2, f'Chỉ bảng nhân 2 được mở nhưng gặp: {q}'
    assert page.inner_text('#res-score').strip() == '10 / 10'
    pr = progress_of(page)
    assert pr['passedTables'] == {}
    for w in pr['wrongPool'].values():
        assert w['op'] == 'mul'


@test
def test_unlock_card_only_offers_unlocked_table(page, ctx):
    load(page, default_progress())
    enter_app(page)
    go_tab(page, 'mul')
    page.click('#mul-filter-bar [data-filter="4"]')
    page.wait_for_selector('#go-prev-test-btn')
    assert 'đang khóa' in page.inner_text('#mul-cards-wrap')
    btn = page.inner_text('#go-prev-test-btn')
    assert 'Bảng nhân 2' in btn and 'Bảng chia 3' not in btn, f'Nút gợi ý sai bảng: {btn!r}'
    page.click('#go-prev-test-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')
    seen = run_quiz(page, [True] * 8 + [False] * 2)
    for q in seen:
        assert q['sym'] == '×' and q['a'] == 2, f'Bài kiểm tra phải là Bảng nhân 2: {q}'
    banner = page.inner_text('#unlock-result-banner')
    assert 'Đã mở khóa Bảng chia 2' in banner, banner
    assert progress_of(page)['passedTables'] == {'mul_2': True}
    page.click('#new-quiz-btn')
    go_tab(page, 'div')
    pill2 = page.inner_text('#div-filter-bar [data-filter="2"]')
    assert '🔒' not in pill2


@test
def test_unlock_fails_below_threshold(page, ctx):
    load(page, default_progress())
    enter_app(page)
    go_tab(page, 'mul')
    page.click('#table-unlock-test-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')
    run_quiz(page, [True] * 7 + [False] * 3)
    assert 'Cần đạt 8/10' in page.inner_text('#unlock-result-banner')
    assert progress_of(page)['passedTables'] == {}
    page.click('#retry-wrong-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')
    assert quiz_total(page) == 3
    run_quiz(page, [True] * 3)
    assert progress_of(page)['passedTables'] == {}
    assert page.locator('#unlock-result-banner').is_hidden()


@test
def test_mode_switch_keeps_passed_tables(page, ctx):
    # Tuần tự pass hết bảng nhân -> chuyển sang Theo cặp vẫn mở mul_3..mul_9
    p = default_progress()
    p['unlockMode'] = 'sequential'
    p['passedTables'] = {f'mul_{n}': True for n in range(2, 10)}
    load(page, p)
    enter_app(page)
    page.click('#open-progress-btn')
    page.wait_for_selector('#progress-modal:not(.hidden)')
    page.click('#unlock-mode-pair')
    page.click('#close-progress-btn')
    page.wait_for_selector('#progress-modal', state='hidden')
    go_tab(page, 'mul')
    for n in range(3, 10):
        pill = page.inner_text(f'#mul-filter-bar [data-filter="{n}"]')
        assert '🔒' not in pill, f'Bảng nhân {n} bị khóa lại sau khi đổi lộ trình: {pill!r}'
    page.click('#mul-filter-bar [data-filter="5"]')
    assert 'đang khóa' not in page.inner_text('#mul-cards-wrap')
    assert 'Bảng nhân 5' in page.inner_text('#mul-cards-wrap')

    # Theo cặp pass mul_2 + div_2 -> chuyển Tuần tự, div_2 vẫn mở và làm quiz được
    p2 = default_progress()
    p2['unlockMode'] = 'paired'
    p2['passedTables'] = {'mul_2': True, 'div_2': True}
    load(page, p2)
    enter_app(page)
    page.click('#open-progress-btn')
    page.wait_for_selector('#progress-modal:not(.hidden)')
    page.click('#unlock-mode-seq')
    page.click('#close-progress-btn')
    page.wait_for_selector('#progress-modal', state='hidden')
    go_tab(page, 'div')
    pill2 = page.inner_text('#div-filter-bar [data-filter="2"]')
    assert '🔒' not in pill2 and '✓' in pill2, f'Bảng chia 2 đã passed nhưng hiển thị: {pill2!r}'
    page.click('#div-filter-bar [data-filter="2"]')
    assert 'đang khóa' not in page.inner_text('#div-cards-wrap')
    go_tab(page, 'quiz')
    page.click('.op-btn[data-op="div"]')
    page.click('#start-quiz-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')
    seen = run_quiz(page, [True] * 10)
    for q in seen:
        assert q['sym'] == ':' and q['a'] % q['b'] == 0 and q['b'] in (2, 3), q


@test
def test_quiz_error_clears_after_valid_selection(page, ctx):
    load(page, default_progress())
    enter_app(page)
    go_tab(page, 'quiz')
    page.click('.op-btn[data-op="div"]')
    page.click('#start-quiz-btn')
    err = page.locator('#quiz-table-error')
    assert err.is_visible()
    assert 'Bảng nhân 2' in err.inner_text()
    assert page.locator('#quiz-play').is_hidden()
    page.click('.op-btn[data-op="mul"]')
    assert err.is_hidden(), f'Thông báo lỗi cũ vẫn hiện: {err.inner_text()!r}'
    page.click('#start-quiz-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')
    page.click('#quit-quiz-btn')
    page.wait_for_selector('#quiz-setup:not(.hidden)')
    assert err.is_hidden()


@test
def test_sequential_division_hint_points_to_next_table(page, ctx):
    p = default_progress()
    p['unlockMode'] = 'sequential'
    p['passedTables'] = {f'mul_{n}': True for n in range(2, 9)}  # mul_2..mul_8 passed
    load(page, p)
    enter_app(page)
    go_tab(page, 'quiz')
    page.click('.op-btn[data-op="div"]')
    page.click('#start-quiz-btn')
    err = page.locator('#quiz-table-error')
    assert err.is_visible()
    text = err.inner_text()
    assert 'Bảng nhân 9' in text and 'Bảng nhân 2' not in text, f'Gợi ý sai cho lộ trình Tuần tự: {text!r}'


@test
def test_weak_quiz_button_count_capped(page, ctx):
    p = default_progress()
    p['passedTables'] = all_passed()
    wp = {}
    for f in range(1, 11):
        wp[f'mul_2_{f}'] = {'op': 'mul', 'a': 2, 'b': f, 'answer': 2 * f, 'misses': 1, 'fixStreak': 0}
    for f in range(1, 6):
        wp[f'mul_3_{f}'] = {'op': 'mul', 'a': 3, 'b': f, 'answer': 3 * f, 'misses': 1, 'fixStreak': 0}
    p['wrongPool'] = wp
    load(page, p)
    enter_app(page)
    go_tab(page, 'quiz')
    btn = page.locator('#start-weak-btn')
    assert btn.is_visible()
    assert btn.inner_text().strip() == 'Ôn lại 10 câu bé hay sai', btn.inner_text()
    btn.click()
    page.wait_for_selector('#quiz-play:not(.hidden)')
    assert quiz_total(page) == 10


@test
def test_quiz_div_error_generic_when_div_unlocked(page, ctx):
    p = default_progress()
    p['passedTables'] = {'mul_2': True}  # paired: div_2 đã mở
    load(page, p)
    enter_app(page)
    go_tab(page, 'quiz')
    page.click('.op-btn[data-op="div"]')
    page.click('#quiz-tables-grid [data-table="2"]')  # bỏ chọn bảng chia duy nhất đang mở
    page.click('#start-quiz-btn')
    err = page.locator('#quiz-table-error')
    assert err.is_visible()
    text = err.inner_text().strip()
    assert text == 'Bé chọn ít nhất 1 bảng đã mở khóa nhé!', text
    assert page.locator('#quiz-play').is_hidden()


@test
def test_unlock_banner_does_not_claim_already_open_table(page, ctx):
    p = default_progress()
    p['unlockMode'] = 'sequential'
    p['passedTables'] = {f'mul_{n}': True for n in range(2, 9)}
    p['passedTables']['div_2'] = True
    load(page, p)
    enter_app(page)
    go_tab(page, 'mul')
    page.click('#mul-filter-bar [data-filter="9"]')
    page.click('#table-unlock-test-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')
    run_quiz(page, [True] * 8 + [False] * 2)
    banner = page.inner_text('#unlock-result-banner')
    assert 'Đã mở khóa' not in banner, banner
    assert 'vượt qua Bảng nhân 9' in banner, banner
    assert progress_of(page)['passedTables']['mul_9'] is True


@test
def test_weak_quiz_skips_locked_tables(page, ctx):
    p = default_progress()  # paired, chưa vượt bảng nào: chỉ mở mul_2; div_2 còn khóa
    p['wrongPool'] = {
        'mul_2_3': {'op': 'mul', 'a': 2, 'b': 3, 'answer': 6, 'misses': 1, 'fixStreak': 0},
        'div_4_2': {'op': 'div', 'a': 4, 'b': 2, 'answer': 2, 'misses': 1, 'fixStreak': 0},
    }
    load(page, p)
    enter_app(page)
    go_tab(page, 'quiz')
    btn = page.locator('#start-weak-btn')
    assert btn.is_visible()
    assert btn.inner_text().strip() == 'Ôn lại 1 câu bé hay sai', btn.inner_text()
    btn.click()
    page.wait_for_selector('#quiz-play:not(.hidden)')
    assert quiz_total(page) == 1, 'Không được đưa câu của bảng chia 2 còn khóa vào bài ôn'
    assert current_question(page) == (2, '×', 3)
    answer_quiz(page, want_correct=True)


@test
def test_wrong_answer_recorded_and_weak_question_retried(page, ctx):
    p = default_progress()
    p['passedTables'] = all_passed()
    p['wrongPool'] = {'mul_7_8': {'op': 'mul', 'a': 7, 'b': 8, 'answer': 56, 'misses': 1, 'fixStreak': 0}}
    load(page, p)
    enter_app(page)
    go_tab(page, 'quiz')
    page.click('.op-btn[data-op="mul"]')
    page.click('.count-btn[data-count="5"]')
    for n in (2, 3, 4, 5, 6, 8, 9):
        page.click(f'#quiz-tables-grid [data-table="{n}"]')
    page.click('#start-quiz-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')
    total = quiz_total(page)
    found = False
    for i in range(total):
        a, sym, b = current_question(page)
        if (a, b) == (7, 8):
            found = True
            answer_quiz(page, want_correct=False)
        else:
            answer_quiz(page, want_correct=True)
        page.click('#next-question-btn')
        if i < total - 1:
            page.wait_for_selector('#feedback-box', state='hidden')
    page.wait_for_selector('#quiz-result:not(.hidden)')
    assert found, 'Câu yếu 7×8 phải được ưu tiên trong bài'
    pr = progress_of(page)
    assert pr['wrongPool']['mul_7_8']['misses'] == 2
    assert pr['wrongPool']['mul_7_8']['fixStreak'] == 0
    page.click('#retry-wrong-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')
    assert quiz_total(page) == 1
    a, sym, b = current_question(page)
    assert (a, b) == (7, 8)
    answer_quiz(page, want_correct=True)
    page.click('#next-question-btn')
    page.wait_for_selector('#quiz-result:not(.hidden)')
    assert progress_of(page)['wrongPool']['mul_7_8']['fixStreak'] == 1


@test
def test_mic_parses_spoken_words_and_full_equation(page, ctx):
    ctx.add_init_script(FAKE_SPEECH)
    p = default_progress()
    p['passedTables'] = all_passed()
    load(page, p)
    enter_app(page)
    go_tab(page, 'quiz')
    page.click('.op-btn[data-op="mul"]')
    for n in (2, 3, 4, 5, 6, 8, 9):
        page.click(f'#quiz-tables-grid [data-table="{n}"]')
    page.click('#start-quiz-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')
    total = quiz_total(page)
    assert total == 10
    factors_seen = set()

    def speak(text):
        page.evaluate('t => { window.__nextTranscript = t; }', text)
        page.click('#mic-btn')

    for i in range(total):
        a, sym, b = current_question(page)
        assert sym == '×' and a == 7, f'Câu hỏi ngoài bảng 7: {a}{sym}{b}'
        factors_seen.add(b)
        ans = answer_value(a, sym, b)
        if i == 0:
            for bad in ('không biết', 'bảy nhân một', 'bảy nhân một bằng', '7 x 8', 'bảy nhân tám xong'):
                speak(bad)
                page.wait_for_function("document.getElementById('mic-status').textContent.indexOf('Chưa nghe rõ') === 0")
                assert page.locator('#feedback-box').is_hidden(), f'Câu {bad!r} không được chấm là đáp án'
        if b == 4:
            transcript = 'bảy nhân bốn là hai mươi tám'  # bé dùng "là" thay cho "bằng"
        elif b == 8:
            transcript = 'bảy nhân tám 56'  # đọc phép tính bằng lời rồi đọc luôn đáp án số
        elif b == 9:
            transcript = '7 x 9 63'  # phép tính viết bằng số, không có dấu bằng
        elif b == 10:
            transcript = '70 xong'  # chỉ đọc đáp án kèm từ đệm; chữ "xong" không phải phép nhân
        else:
            transcript = 'bảy nhân ' + viet_number(b) + ' bằng ' + viet_number(ans)
        speak(transcript)
        page.wait_for_selector('#feedback-box:not(.hidden)')
        fb = page.inner_text('#feedback-line')
        assert 'Đúng' in fb, f'Giọng nói {transcript!r} cho {a}{sym}{b} bị chấm sai: {fb!r}'
        assert page.inner_text('#q-blank').strip() == str(ans)
        page.click('#next-question-btn')
        if i < total - 1:
            page.wait_for_selector('#feedback-box', state='hidden')
    page.wait_for_selector('#quiz-result:not(.hidden)')
    assert factors_seen == set(range(1, 11)), f'Thiếu câu trong bảng 7: {factors_seen}'
    assert page.inner_text('#res-score').strip() == '10 / 10'


@test
def test_quiz_both_mode_mixed_locks_and_weak_filter(page, ctx):
    p = default_progress()
    p['passedTables'] = {'mul_2': True, 'div_2': True}  # paired: mở mul_2, div_2, mul_3; div_3 còn khóa
    p['wrongPool'] = {
        'mul_2_4': {'op': 'mul', 'a': 2, 'b': 4, 'answer': 8, 'misses': 2, 'fixStreak': 0},
        'div_4_2': {'op': 'div', 'a': 4, 'b': 2, 'answer': 2, 'misses': 2, 'fixStreak': 0},
        'div_9_3': {'op': 'div', 'a': 9, 'b': 3, 'answer': 3, 'misses': 2, 'fixStreak': 0},
    }
    load(page, p)
    enter_app(page)
    go_tab(page, 'quiz')
    page.click('#start-quiz-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')
    seen = run_quiz(page, [True] * 10)
    for q in seen:
        if q['sym'] == '×':
            assert q['a'] in (2, 3), f'Câu nhân ngoài bảng đã mở: {q}'
        else:
            assert q['b'] == 2, f'Câu chia từ bảng còn khóa: {q}'
    assert any(q['sym'] == '×' and q['a'] == 2 and q['b'] == 4 for q in seen), 'Câu yếu bảng nhân 2 phải được ưu tiên'
    assert any(q['sym'] == ':' and q['b'] == 2 for q in seen), 'Câu yếu bảng chia 2 phải được ưu tiên'
    assert progress_of(page)['wrongPool'].get('div_9_3') is not None, 'Câu yếu của bảng chia còn khóa không được đụng tới'


@test
def test_lock_card_with_prev_unlocked_points_to_prev(page, ctx):
    p = default_progress()
    p['passedTables'] = {'mul_2': True}  # paired: div_2 đã mở, mul_3 còn khóa
    load(page, p)
    enter_app(page)
    go_tab(page, 'mul')
    page.click('#mul-filter-bar [data-filter="3"]')
    page.wait_for_selector('#go-prev-test-btn')
    assert 'đang khóa' in page.inner_text('#mul-cards-wrap')
    btn = page.inner_text('#go-prev-test-btn')
    assert 'Bảng chia 2' in btn, btn
    page.click('#go-prev-test-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')
    seen = run_quiz(page, [True] * 8 + [False] * 2)
    for q in seen:
        assert q['sym'] == ':' and q['b'] == 2 and q['a'] % 2 == 0, q
    assert 'Đã mở khóa Bảng nhân 3' in page.inner_text('#unlock-result-banner')
    assert progress_of(page)['passedTables'] == {'mul_2': True, 'div_2': True}


@test
def test_modal_blocks_quiz_shortcuts_and_reset_mid_quiz(page, ctx):
    load(page, default_progress())
    enter_app(page)
    go_tab(page, 'quiz')
    page.click('#start-quiz-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')
    assert page.inner_text('#quiz-progress-text').startswith('Câu 1/')
    page.click('#open-progress-btn')
    page.wait_for_selector('#progress-modal:not(.hidden)')
    # Bỏ focus khỏi nút Đóng để Enter không kích hoạt nút (hành vi chuẩn của trình duyệt),
    # nhờ vậy kiểm tra được phím tắt bài học bị chặn khi hộp thoại mở.
    page.evaluate('document.activeElement && document.activeElement.blur()')
    page.keyboard.press('1')
    page.keyboard.press('Enter')
    page.wait_for_timeout(150)
    assert page.locator('#progress-modal').is_visible(), 'Hộp thoại không được tự đóng khi bấm phím tắt bài học'
    assert page.locator('#feedback-box').is_hidden(), 'Phím tắt bài học không được chạy khi hộp thoại đang mở'
    assert page.inner_text('#quiz-progress-text').startswith('Câu 1/')
    page.click('#reset-progress-btn')
    page.click('#reset-confirm-btn')
    assert page.locator('#quiz-play').is_hidden()
    assert page.locator('#quiz-setup').is_visible()
    page.keyboard.press('Escape')
    page.wait_for_selector('#progress-modal', state='hidden')
    assert page.evaluate('document.activeElement && document.activeElement.id') == 'open-progress-btn'
    assert page.locator('#quiz-setup').is_visible()
    cls = page.get_attribute('#quiz-tables-grid [data-table="2"]', 'class') or ''
    assert 'bg-sky-500' in cls
    assert 'bg-orange-50' in (page.get_attribute('.op-btn[data-op="both"]', 'class') or '')
    page.click('#start-quiz-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')


@test
def test_progress_star_display(page, ctx):
    p = default_progress()
    p['tables']['mul_2'] = {'attempts': 5, 'correct': 5}
    p['tables']['mul_3'] = {'attempts': 4, 'correct': 3}
    p['tables']['mul_4'] = {'attempts': 3, 'correct': 1}
    p['tables']['mul_5'] = {'attempts': 2, 'correct': 2}
    load(page, p)
    enter_app(page)
    page.click('#open-progress-btn')
    page.wait_for_selector('#progress-modal:not(.hidden)')
    rows = page.locator('#progress-table-list > div')
    assert rows.count() == 8
    assert '★★★' in rows.nth(0).inner_text()
    assert '★★☆' in rows.nth(1).inner_text()
    assert '★☆☆' in rows.nth(2).inner_text()
    assert '☆☆☆' in rows.nth(3).inner_text()


@test
def test_pet_tick_runs_only_on_pet_tab(page, ctx):
    seed = int(time.time() * 1000)
    p = default_progress()
    p['totalStars'] = 10
    p['walletStars'] = 10
    p['pet'].update({
        'adopted': True, 'species': 'bear', 'name': 'Gấu', 'energy': 30, 'hunger': 80,
        'sleeping': True, 'lastUpdatedAt': seed,
    })
    load(page, p)
    enter_app(page)
    go_tab(page, 'pet')
    page.wait_for_selector('#pet-room-wrap:not(.hidden)')
    snap0 = pet_snapshot(page)
    t0 = snap0['last']
    page.wait_for_function(
        '([k, t]) => JSON.parse(localStorage.getItem(k)).pet.lastUpdatedAt > t',
        arg=[PROGRESS_KEY, t0], timeout=8000,
    )
    snap1 = pet_snapshot(page)
    t1 = snap1['last']
    # Ngủ không có giường: +60 năng lượng/phút = +1%/giây; mong đợi suy ra từ mốc thời gian đã lưu
    # (không phụ thuộc tốc độ tải trang trên máy chậm).
    expected = min(100, 30 + (t1 - seed) / 1000.0)
    assert t1 > t0, 'Timer 4 giây phải cập nhật lastUpdatedAt khi đang ở tab Thú cưng'
    assert snap1['storedEnergy'] > snap0['storedEnergy'], 'Timer phải hồi năng lượng khi đang ngủ'
    assert abs(snap1['shownEnergy'] - snap1['storedEnergy']) <= 1
    assert abs(snap1['shownEnergy'] - expected) <= 1.5, (
        f"Năng lượng hiển thị {snap1['shownEnergy']}% lệch mong đợi {expected:.1f}%"
    )
    go_tab(page, 'mul')
    page.wait_for_timeout(4300)
    t2 = progress_of(page)['pet']['lastUpdatedAt']
    assert t2 == t1, 'Timer thú cưng không được ghi dữ liệu khi đang ở tab khác'
    go_tab(page, 'pet')
    page.wait_for_selector('#pet-room-wrap:not(.hidden)')
    snap3 = pet_snapshot(page)
    t3 = snap3['last']
    assert t3 > t2
    assert snap3['storedEnergy'] > snap1['storedEnergy'], 'Quay lại tab phải hồi sức bù theo thời gian đã trôi qua'
    expected2 = min(100, 30 + (t3 - seed) / 1000.0)
    assert abs(snap3['shownEnergy'] - snap3['storedEnergy']) <= 1
    assert abs(snap3['shownEnergy'] - expected2) <= 1.5, (
        f"Năng lượng quay lại {snap3['shownEnergy']}% lệch mong đợi {expected2:.1f}%"
    )


@test
def test_pet_unlock_and_adopt(page, ctx):
    load(page, default_progress())
    enter_app(page)
    go_tab(page, 'pet')
    assert page.locator('#pet-locked').is_visible()
    assert page.locator('#pet-adopt').is_hidden()
    assert '0 / 10 sao' in page.inner_text('#pet-unlock-count')
    p = default_progress()
    p['totalStars'] = 10
    p['walletStars'] = 10
    load(page, p)
    enter_app(page)
    go_tab(page, 'pet')
    assert page.locator('#pet-adopt').is_visible()
    assert page.locator('#pet-locked').is_hidden()
    page.click('.adopt-choice-btn[data-species="fox"]')
    page.fill('#pet-name-input', 'Miu')
    page.click('#pet-adopt-btn')
    page.wait_for_selector('#pet-room-wrap:not(.hidden)')
    assert page.inner_text('#pet-title-name') == 'Miu'
    assert page.inner_text('#pet-wallet-stars') == '10'
    assert page.locator('#pet-sprite svg').count() == 1
    pr = progress_of(page)
    assert pr['pet']['adopted'] and pr['pet']['species'] == 'fox' and pr['pet']['name'] == 'Miu'


@test
def test_pet_sleep_regen_consistent(page, ctx):
    for bed in (False, True):
        seed = int(time.time() * 1000)
        p = default_progress()
        p['totalStars'] = 10
        p['walletStars'] = 10
        p['pet'].update({
            'adopted': True,
            'species': 'bear',
            'name': 'Gấu',
            'hunger': 80,
            'energy': 0,
            'sleeping': True,
            'lastUpdatedAt': seed - 60000,
            'items': {'plant': False, 'ball': False, 'lamp': False, 'bed': bed},
        })
        load(page, p)
        enter_app(page)
        go_tab(page, 'pet')
        page.wait_for_selector('#pet-room-wrap:not(.hidden)')
        snap = pet_snapshot(page)
        elapsed_ms = snap['last'] - (seed - 60000)
        assert elapsed_ms >= 60000, f'Phải trôi qua ít nhất 60s kể từ mốc seed: {elapsed_ms}ms'
        rate = 90 if bed else 60  # năng lượng hồi mỗi phút khi ngủ
        expected = min(100, rate * elapsed_ms / 60000.0)
        assert abs(snap['shownEnergy'] - snap['storedEnergy']) <= 1
        assert abs(snap['shownEnergy'] - expected) <= 1, (
            f"bed={bed}: năng lượng sau {elapsed_ms / 1000:.1f}s ngủ = {snap['shownEnergy']}%, "
            f'mong đợi ~{expected:.1f}%'
        )
        assert 'pet-room-night' in (page.get_attribute('#pet-room', 'class') or '')


@test
def test_reset_syncs_quiz_and_pet_views(page, ctx):
    p = default_progress()
    p['passedTables'] = all_passed()
    p['totalStars'] = 10
    p['walletStars'] = 10
    p['pet'].update({'adopted': True, 'species': 'fox', 'name': 'Miu'})
    load(page, p)
    enter_app(page)
    go_tab(page, 'quiz')
    page.click('#quiz-tables-grid [data-table="2"]')  # bỏ chọn bảng 2
    go_tab(page, 'pet')
    page.wait_for_selector('#pet-room-wrap:not(.hidden)')
    page.click('#open-progress-btn')
    page.wait_for_selector('#progress-modal:not(.hidden)')
    page.click('#reset-progress-btn')
    page.wait_for_selector('#reset-confirm-box:not(.hidden)')
    page.click('#reset-confirm-btn')
    page.click('#close-progress-btn')
    page.wait_for_selector('#progress-modal', state='hidden')
    assert page.locator('#pet-locked').is_visible(), 'Pet cũ vẫn hiển thị sau khi đặt lại dữ liệu'
    assert page.locator('#pet-room-wrap').is_hidden()
    go_tab(page, 'quiz')
    cls = page.get_attribute('#quiz-tables-grid [data-table="2"]', 'class') or ''
    assert 'bg-sky-500' in cls, f'Bảng 2 không được chọn sẵn sau khi reset: {cls!r}'
    page.click('#start-quiz-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')
    assert page.locator('#quiz-table-error').is_hidden()


@test
def test_addsub_generation_and_wrong_retry(page, ctx):
    load(page, default_progress())
    enter_app(page)
    go_tab(page, 'addsub')
    combos = [('add', 'no'), ('add', 'yes'), ('sub', 'no'), ('sub', 'yes')]
    for op, carry in combos:
        if page.locator('#addsub-result').is_visible():
            page.click('#as-new-btn')
        page.click(f'.as-op-btn[data-as-op="{op}"]')
        page.click(f'.as-carry-btn[data-as-carry="{carry}"]')
        page.click('.as-count-btn[data-as-count="5"]')
        page.click('#as-start-btn')
        page.wait_for_selector('#addsub-play:not(.hidden)')
        assert addsub_total(page) == 5
        for i in range(5):
            a, sym, b = addsub_question(page)
            ah, at, au = a // 100, (a // 10) % 10, a % 10
            bh, bt, bu = b // 100, (b // 10) % 10, b % 10
            ans = a + b if op == 'add' else a - b
            assert 100 <= a <= 999 and 100 <= b <= 999, (a, b)
            assert 100 <= ans <= 999, (a, sym, b, ans)
            if op == 'add' and carry == 'no':
                assert au + bu < 10 and at + bt < 10 and ah + bh < 10, f'Có nhớ trong chế độ không nhớ: {a}+{b}'
            if op == 'add' and carry == 'yes':
                assert au + bu >= 10 or at + bt >= 10, f'Không có nhớ trong chế độ có nhớ: {a}+{b}'
            if op == 'sub' and carry == 'no':
                assert au >= bu and at >= bt and ah >= bh, f'Có mượn trong chế độ không nhớ: {a}-{b}'
            if op == 'sub' and carry == 'yes':
                assert au < bu or at < bt, f'Không có mượn trong chế độ có nhớ: {a}-{b}'
            page.click(f'#as-choice-area .as-choice-btn[data-as-val="{ans}"]')
            page.wait_for_selector('#as-feedback-box:not(.hidden)')
            assert 'Chính xác' in page.inner_text('#as-feedback-line')
            page.click('#as-next-btn')
            if i < 4:
                page.wait_for_selector('#as-feedback-box', state='hidden')
        page.wait_for_selector('#addsub-result:not(.hidden)')
        assert page.inner_text('#as-res-score').strip() == '5 / 5'

    # Sai 1 câu -> có gợi ý, xem lại câu sai, làm lại đúng
    page.click('#as-new-btn')
    page.click('.as-op-btn[data-as-op="add"]')
    page.click('.as-carry-btn[data-as-carry="no"]')
    page.click('.as-count-btn[data-as-count="5"]')
    page.click('#as-start-btn')
    page.wait_for_selector('#addsub-play:not(.hidden)')
    a, sym, b = addsub_question(page)
    ans = a + b
    vals = page.eval_on_selector_all('#as-choice-area .as-choice-btn', 'els => els.map(e => Number(e.dataset.asVal))')
    page.click(f'#as-choice-area .as-choice-btn[data-as-val="{next(v for v in vals if v != ans)}"]')
    page.wait_for_selector('#as-feedback-box:not(.hidden)')
    assert 'Hàng đơn vị' in page.inner_text('#as-feedback-hint')
    page.click('#as-next-btn')
    for _ in range(4):
        page.wait_for_selector('#as-feedback-box', state='hidden')
        a, sym, b = addsub_question(page)
        ans = a + b
        page.click(f'#as-choice-area .as-choice-btn[data-as-val="{ans}"]')
        page.wait_for_selector('#as-feedback-box:not(.hidden)')
        page.click('#as-next-btn')
    page.wait_for_selector('#addsub-result:not(.hidden)')
    assert page.inner_text('#as-res-score').strip() == '4 / 5'
    assert page.locator('#as-review-section').is_visible()
    page.click('#as-retry-wrong-btn')
    page.wait_for_selector('#addsub-play:not(.hidden)')
    assert addsub_total(page) == 1
    a, sym, b = addsub_question(page)
    page.click(f'#as-choice-area .as-choice-btn[data-as-val="{a + b}"]')
    page.wait_for_selector('#as-feedback-box:not(.hidden)')
    page.click('#as-next-btn')
    page.wait_for_selector('#addsub-result:not(.hidden)')
    assert page.inner_text('#as-res-score').strip() == '1 / 1'


@test
def test_keyboard_shortcuts_quiz_and_addsub(page, ctx):
    p = default_progress()
    p['passedTables'] = all_passed()
    load(page, p)
    enter_app(page)
    go_tab(page, 'quiz')
    page.click('.op-btn[data-op="mul"]')
    page.click('.count-btn[data-count="5"]')
    page.click('#start-quiz-btn')
    page.wait_for_selector('#quiz-play:not(.hidden)')
    page.keyboard.press('1')
    page.wait_for_selector('#feedback-box:not(.hidden)')
    page.keyboard.press('Enter')
    page.wait_for_selector('#feedback-box', state='hidden')
    assert '2/5' in page.inner_text('#quiz-progress-text')
    page.click('#quit-quiz-btn')
    go_tab(page, 'addsub')
    page.click('.as-count-btn[data-as-count="5"]')
    page.click('#as-start-btn')
    page.wait_for_selector('#addsub-play:not(.hidden)')
    page.keyboard.press('2')
    page.wait_for_selector('#as-feedback-box:not(.hidden)')
    page.keyboard.press('Enter')
    page.wait_for_selector('#as-feedback-box', state='hidden')
    assert '2/5' in page.inner_text('#as-progress-text')


@test
def test_corrupt_storage_falls_back_to_defaults(page, ctx):
    page.goto(BASE_URL, wait_until='load')
    page.evaluate("k => localStorage.setItem(k, '{not json')", PROGRESS_KEY)
    page.reload(wait_until='load')
    assert page.locator('#welcome-form').is_visible()
    page.goto(BASE_URL, wait_until='load')
    weird = {
        'kidName': 123, 'totalStars': 'x', 'tables': 'bad', 'passedTables': {'hack': True, 'mul_2': True},
        'wrongPool': {'x': {'op': 'div', 'a': -1, 'b': 2, 'answer': 3}},
        'pet': {'adopted': True, 'species': 'dragon', 'hunger': 999, 'energy': -5},
    }
    page.evaluate('([k, v]) => localStorage.setItem(k, JSON.stringify(v))', [PROGRESS_KEY, weird])
    page.reload(wait_until='load')
    assert page.locator('#welcome-form').is_visible()  # kidName không hợp lệ -> ''
    enter_app(page)
    go_tab(page, 'pet')
    assert page.locator('#pet-locked').is_visible()  # 0 sao -> chưa mở khóa
    # Dữ liệu âm / ngày không hợp lệ phải được làm sạch thay vì hiển thị số âm
    weird2 = {
        'kidName': 'Bin', 'totalStars': -50, 'walletStars': -9, 'totalAnswered': -3,
        'dayStreak': -7, 'lastStudyDate': 'garbage',
        'pet': {'adopted': True, 'species': 'bear', 'name': 'Gấu', 'hunger': 50, 'energy': 50},
    }
    page.evaluate('([k, v]) => localStorage.setItem(k, JSON.stringify(v))', [PROGRESS_KEY, weird2])
    page.reload(wait_until='load')
    assert page.locator('#welcome-return').is_visible()
    stats = page.inner_text('#welcome-saved-stats')
    assert '0 sao' in stats and '0 câu' in stats, stats
    enter_app(page)
    assert page.inner_text('#header-stars').strip() == '0'
    go_tab(page, 'pet')
    assert page.locator('#pet-locked').is_visible()


@test
def test_accessibility_and_metadata(page, ctx):
    load(page)
    assert page.get_attribute('html', 'lang') == 'vi'
    meta = page.locator('meta[name="description"]')
    assert meta.count() == 1 and (page.get_attribute('meta[name="description"]', 'content') or '').strip() != ''
    assert page.locator('link[rel="icon"]').count() == 1
    for mid in ('progress-modal', 'guide-modal', 'shop-modal'):
        assert page.get_attribute(f'#{mid}', 'role') == 'dialog', mid
        assert page.get_attribute(f'#{mid}', 'aria-modal') == 'true', mid
    for bid in ('sound-toggle', 'read-question-btn', 'close-guide-btn', 'close-progress-btn', 'close-shop-btn'):
        assert (page.get_attribute(f'#{bid}', 'aria-label') or '').strip() != '', f'Thiếu aria-label cho #{bid}'
    page.fill('#kid-name-input', 'Bin')
    page.click('#welcome-start-btn')
    page.wait_for_selector('#app-main:not(.hidden)')
    page.click('#open-guide-btn')
    page.wait_for_selector('#guide-modal:not(.hidden)')
    assert page.evaluate('document.activeElement && document.activeElement.id') == 'close-guide-btn'
    page.keyboard.press('Escape')
    page.wait_for_selector('#guide-modal', state='hidden')
    assert page.evaluate('document.activeElement && document.activeElement.id') == 'open-guide-btn'
    # Trình duyệt không tự focus nút khi bấm (như Safari/iOS): vẫn phải trả focus về nút mở
    page.evaluate("document.getElementById('open-guide-btn').click()")
    page.wait_for_selector('#guide-modal:not(.hidden)')
    page.keyboard.press('Escape')
    page.wait_for_selector('#guide-modal', state='hidden')
    assert page.evaluate('document.activeElement && document.activeElement.id') == 'open-guide-btn'
    page.click('#open-progress-btn')
    page.wait_for_selector('#progress-modal:not(.hidden)')
    assert page.evaluate('document.activeElement && document.activeElement.id') == 'close-progress-btn'
    for _ in range(30):
        page.keyboard.press('Tab')
        inside = page.evaluate("document.getElementById('progress-modal').contains(document.activeElement)")
        assert inside, 'Focus thoát ra khỏi modal khi nhấn Tab'
    page.keyboard.press('Escape')
    page.wait_for_selector('#progress-modal', state='hidden')
    assert page.evaluate('document.activeElement && document.activeElement.id') == 'open-progress-btn'


@test
def test_static_html_js_integrity(page, ctx):
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    assert not re.search(r'<script[^>]+src=["\']https?://', html), 'Còn script tải từ CDN'
    assert not re.search(r'<link[^>]+href=["\']https?://', html), 'Còn stylesheet tải từ CDN'
    ids = re.findall(r'id="([^"]+)"', html)
    dupes = sorted({i for i in set(ids) if ids.count(i) > 1})
    assert not dupes, f'ID bị trùng: {dupes}'
    refs = set(re.findall(r"\$\('([A-Za-z0-9_-]+)'\)", html))
    missing = sorted(r for r in refs if f'id="{r}"' not in html)
    assert not missing, f'Thiếu phần tử cho $(): {missing}'
    assert 'sourceMappingURL' not in html, 'Còn sourceMappingURL sót lại trong bundle nhúng'
    node = shutil.which('node')
    assert node, 'Cần cài Node.js 18+ để kiểm tra cú pháp JS tĩnh (test_static_html_js_integrity)'
    scripts = re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, flags=re.S)
    assert scripts, 'Không tìm thấy script inline'
    for i, js in enumerate(scripts):
        if not js.strip():
            continue
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
            f.write(js)
            tmp = f.name
        try:
            res = subprocess.run([node, '--check', tmp], capture_output=True, text=True, encoding='utf-8', errors='replace')
            assert res.returncode == 0, f'Inline script #{i} lỗi cú pháp: {res.stderr[:500]}'
        finally:
            Path(tmp).unlink(missing_ok=True)


# --------------------------------------------------------------------------
# Runner
# --------------------------------------------------------------------------
def main():
    global BASE_URL, ORIGIN
    httpd, port = start_server()
    ORIGIN = f'http://127.0.0.1:{port}'
    BASE_URL = ORIGIN + '/index.html'
    filters = sys.argv[1:]
    passed = 0
    failures = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for fn in TESTS:
            if filters and not any(f in fn.__name__ for f in filters):
                continue
            ctx = browser.new_context(viewport={'width': 1000, 'height': 900})
            page = ctx.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(f'pageerror: {e}'))
            page.on('console', lambda m: errors.append(f'console.error: {m.text}') if m.type == 'error' else None)
            t0 = time.time()
            try:
                fn(page, ctx)
                assert not errors, 'Lỗi console/page: ' + ' | '.join(errors)
                passed += 1
                print(f'PASS  {fn.__name__} ({time.time() - t0:.1f}s)')
            except Exception as exc:  # noqa: BLE001
                failures.append((fn.__name__, traceback.format_exc()))
                print(f'FAIL  {fn.__name__} ({time.time() - t0:.1f}s): {exc}')
            finally:
                ctx.close()
        browser.close()
    httpd.shutdown()
    total = passed + len(failures)
    print(f'\n{passed}/{total} test đạt.')
    if failures:
        print('\nChi tiết lỗi:')
        for name, tb in failures:
            print(f'\n--- {name} ---\n{tb}')
        sys.exit(1)


if __name__ == '__main__':
    main()
