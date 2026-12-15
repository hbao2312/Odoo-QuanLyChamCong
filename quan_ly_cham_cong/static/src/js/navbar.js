/** @odoo-module **/

import { registry } from "@web/core/registry";

const ROOT_MENU = "quan_ly_cham_cong.menu_quan_ly_cham_cong";
// Tên đề tài hiển thị trên tab/cửa sổ Odoo.
const PROJECT_TITLE = "Odoo – Quản lý chấm công nhân viên tại công ty công nghệ thông tin";
const MENU_GROUPS = {
    menu_nhan_vien: "menu_nhom_nhan_su",
    menu_phong_ban: "menu_nhom_nhan_su",
    menu_ca_lam_viec: "menu_nhom_cham_cong",
    menu_cham_cong: "menu_nhom_cham_cong",
    menu_phan_ca: "menu_nhom_cham_cong",
    menu_dieu_chinh: "menu_nhom_cham_cong",
    menu_lich_su: "menu_nhom_cham_cong",
    menu_bao_cao: "menu_nhom_bao_cao",
};
const PREFIX = "quan_ly_cham_cong.";

// Đường dẫn do Odoo 20 tạo: /odoo/<actionPath hoặc action-ID>.
// Nhận cả biểu mẫu /odoo/action-123/45 và chuỗi điều hướng lồng nhau.
export function findAttendanceMenu(menus, pathname) {
    const segments = pathname.split("/").filter(Boolean);
    let selected = null;
    let position = -1;
    for (const item of menus) {
        if (!item.xmlid?.startsWith(PREFIX) || item.xmlid === ROOT_MENU || !item.actionID) {
            continue;
        }
        const token = item.actionPath || `action-${item.actionID}`;
        const index = segments.lastIndexOf(token);
        if (index > position) {
            position = index;
            selected = item.xmlid;
        }
    }
    return selected;
}

registry.category("services").add("cham_cong_navbar", {
    dependencies: ["menu"],
    start(env, { menu }) {
        let scheduled = false;
        let nativeTitle = document.title;
        let wasInApp = false;
        function updateTitle(inApp) {
            if (inApp) {
                if (document.title !== PROJECT_TITLE) {
                    nativeTitle = document.title;
                    document.title = PROJECT_TITLE;
                }
            } else if (wasInApp && document.title === PROJECT_TITLE) {
                document.title = nativeTitle;
            }
            wasInApp = inApp;
        }
        function updateSelection() {
            scheduled = false;
            const inApp = menu.getCurrentApp()?.xmlid === ROOT_MENU;
            updateTitle(inApp);
            const selected = inApp
                ? findAttendanceMenu(menu.getAll(), window.location.pathname)
                : null;
            const group = selected ? MENU_GROUPS[selected.slice(PREFIX.length)] : null;
            const nodes = document.querySelectorAll(
                `.o_main_navbar [data-menu-xmlid^="${PREFIX}"], ` +
                `.o-dropdown--menu [data-menu-xmlid^="${PREFIX}"], ` +
                `.o_app_menu_sidebar [data-menu-xmlid^="${PREFIX}"]`
            );
            for (const node of nodes) {
                const active = node.dataset.menuXmlid === selected;
                const groupActive = Boolean(group) && node.dataset.menuXmlid === PREFIX + group;
                node.classList.toggle("o_cc_group_selected", groupActive);
                node.classList.toggle("o_cc_selected", active);
                if (active) {
                    node.setAttribute("aria-current", "page");
                } else if (node.getAttribute("aria-current") === "page") {
                    node.removeAttribute("aria-current");
                }
            }
        }
        function scheduleUpdate() {
            if (!scheduled) {
                scheduled = true;
                window.requestAnimationFrame(updateSelection);
            }
        }
        // Theo dõi lúc view/menu mới được dựng, không can thiệp thao tác mở menu.
        // Chỉ theo dõi childList nên đổi class/aria-current không gây vòng lặp.
        const observer = new MutationObserver(scheduleUpdate);
        observer.observe(document.body, { childList: true, subtree: true });
        // Odoo thay đổi tiêu đề khi mở danh sách/bản ghi; giữ tên đề tài trong app này.
        const titleObserver = new MutationObserver(scheduleUpdate);
        titleObserver.observe(document.head, { childList: true, subtree: true, characterData: true });
        window.addEventListener("popstate", scheduleUpdate);
        window.addEventListener("hashchange", scheduleUpdate);
        env.bus.addEventListener("MENUS:APP-CHANGED", scheduleUpdate);
        env.bus.addEventListener("ROUTE_CHANGE", scheduleUpdate);
        scheduleUpdate();
        return {};
    },
});
