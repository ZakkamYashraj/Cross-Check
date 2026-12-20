// Right-click on highlighted text -> "Cross-Check this claim" -> opens the side panel.
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: "cross-check",
    title: "Cross-Check this claim",
    contexts: ["selection"],
  });
  chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });
});

chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (info.menuItemId !== "cross-check") return;
  // Open first, synchronously, while Chrome still counts this as a click.
  chrome.sidePanel.open({ tabId: tab.id });
  chrome.storage.session.set({ claim: info.selectionText, ts: Date.now() });
});
