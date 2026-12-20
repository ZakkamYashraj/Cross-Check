// Right-click on highlighted text -> "Check this claim" -> opens the side panel.
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: "cross-check",
    title: "Cross-Check this claim",
    contexts: ["selection"],
  });
  chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId !== "cross-check") return;
  await chrome.storage.session.set({ claim: info.selectionText, ts: Date.now() });
  chrome.sidePanel.open({ tabId: tab.id });
});
