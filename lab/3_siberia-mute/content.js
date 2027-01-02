const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function addSiberiaButtons() {
  const actionBars = document.querySelectorAll('div[role="group"]');

  actionBars.forEach((actionBar) => {
    if (actionBar.querySelector('.siberia-mute-btn')) return;

    const hasEngagementBtn = actionBar.querySelector('.x-engagement-button');
    if (!hasEngagementBtn) return;

    const wrapper = document.createElement('div');
    wrapper.className = 'min-w-0 flex-1';

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'group x-engagement-button transition-colors text-secondary siberia-mute-btn';
    btn.style.color = '#ff5252';
    btn.innerHTML = `
      <span class="x-engagement-pill h-9 px-2.5 before:bg-red-500/10" style="font-size: 12px; font-weight: bold; white-space: nowrap;">
        ☭シベリア送り
      </span>
    `;

    btn.addEventListener('click', async (e) => {
      e.preventDefault();
      e.stopPropagation();

      const tweet = actionBar.closest('div[role="article"]') || actionBar.closest('article');
      const caret = tweet?.querySelector('button[aria-label*="もっと見る"], button[aria-label*="More"], button[data-testid="caret"]');

      if (!caret) {
        console.warn('[シベリア送り] エラー: メニューボタンが見つかりません');
        return;
      }

      caret.click();

      for (let i = 0; i < 15; i++) {
        await sleep(50);
        const menuItems = document.querySelectorAll('[role="menuitem"]');
        const muteItem = Array.from(menuItems).find(
          (el) => el.textContent.includes('ミュート') && !el.textContent.includes('解除')
        );
        if (muteItem) {
          muteItem.click();
          const pill = btn.querySelector('.x-engagement-pill');
          if (pill) pill.textContent = '送り済み';
          btn.style.color = '#888';
          btn.disabled = true;
          return;
        }
      }
      console.warn('[シベリア送り] エラー: ミュートが見つかりませんでした');
    });

    const rightGroup = actionBar.querySelector(':scope > div.shrink-0');
    if (rightGroup) {
      actionBar.insertBefore(wrapper, rightGroup);
    }
    else
    {
        actionBar.appendChild(wrapper);
    }
    wrapper.appendChild(btn);
  });
}

const observer = new MutationObserver(addSiberiaButtons);
observer.observe(document.body, { childList: true, subtree: true });
addSiberiaButtons();
