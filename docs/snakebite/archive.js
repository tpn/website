// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Trent Nelson

const notice = document.querySelector('.capsule');
const key = 'snakebite-history-dismissed';

try {
  notice.hidden = sessionStorage.getItem(key) === 'yes';
} catch {
  // The close button still works if storage is disabled.
}

notice.querySelector('button').addEventListener('click', () => {
  notice.hidden = true;
  try {
    sessionStorage.setItem(key, 'yes');
  } catch {
    // Dismiss only on the current page.
  }
});
