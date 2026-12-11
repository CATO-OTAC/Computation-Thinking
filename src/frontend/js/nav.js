/**
 * Travel Planner - Unified Navigation Component Logic
 * Quản lý menu đáp ứng (mobile toggle, bàn phím, aria-expanded) và phiên đăng nhập.
 */
import { SessionStorage } from "./api.js?v=11";
import { mountWeatherNotifications } from "./weather-notifications.js?v=2";

export function initGlobalNav(activePageKey = "") {
  const toggleBtn = document.querySelector(".nav-toggle-btn");
  const navLinks = document.querySelector(".nav-links-wrap");

  if (toggleBtn && navLinks) {
    toggleBtn.addEventListener("click", () => {
      const isExpanded = toggleBtn.getAttribute("aria-expanded") === "true";
      toggleBtn.setAttribute("aria-expanded", String(!isExpanded));
      navLinks.classList.toggle("is-open", !isExpanded);
    });

    // Close on Escape key
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && navLinks.classList.contains("is-open")) {
        navLinks.classList.remove("is-open");
        toggleBtn.setAttribute("aria-expanded", "false");
        toggleBtn.focus();
      }
    });

    // Close on click outside
    document.addEventListener("click", (e) => {
      if (!navLinks.contains(e.target) && !toggleBtn.contains(e.target)) {
        if (navLinks.classList.contains("is-open")) {
          navLinks.classList.remove("is-open");
          toggleBtn.setAttribute("aria-expanded", "false");
        }
      }
    });
  }

  // Active state highlighting
  if (activePageKey) {
    document.querySelectorAll(".nav-item, .user-badge-pill").forEach((item) => {
      if (item.dataset.nav === activePageKey) {
        item.classList.add("active");
        item.setAttribute("aria-current", "page");
      }
    });
  }

  // Check login state
  const user = SessionStorage.getUser();
  const authLink = document.getElementById("nav-auth-link");
  const userBadge = document.getElementById("nav-user-badge");
  const usernameSpan = document.getElementById("nav-username");
  const managerLink = document.getElementById("nav-manager-link");
  let managerReviewsLink = document.getElementById("nav-manager-reviews-link");
  const plannerLinks = document.querySelectorAll(".nav-item[data-nav='planner'], a[href*='planner.html'].nav-item");
  const surveyLinks = document.querySelectorAll(".nav-item[data-nav='survey'], a[href*='survey.html'].nav-item");
  const homeLinks = document.querySelectorAll(".nav-item[data-nav='home'], a[href='index.html'].nav-item, a[href='/index.html'].nav-item, .nav-home-link");
  const brandLinks = document.querySelectorAll(".nav-brand");

  const header = document.querySelector(".app-nav .nav-container");
  if (user && user.role !== "manager" && header) mountWeatherNotifications(header, toggleBtn);

  if (user) {
    if (authLink) authLink.style.display = "none";
    if (userBadge) {
      userBadge.style.display = "inline-flex";
      if (usernameSpan) {
        usernameSpan.textContent = user.name;
        usernameSpan.title = `${user.name} (${user.email})`;
      }
    }

    // Xử lý phân quyền nghiêm ngặt cho Quản trị viên
    if (user.role === "manager") {
      if (userBadge) userBadge.classList.add("manager");

      // 1. Quản trị viên KHÔNG được vào trang chủ hoặc chức năng du khách
      homeLinks.forEach((el) => { el.style.display = "none"; });
      plannerLinks.forEach((el) => { el.style.display = "none"; });
      surveyLinks.forEach((el) => { el.style.display = "none"; });

      // 2. Bấm vào Logo thương hiệu sẽ chuyển về trang Quản lý địa điểm thay vì Trang chủ
      brandLinks.forEach((el) => {
        el.setAttribute("href", "manager.html");
      });

      // 3. Hiển thị các chức năng Quản trị nghiệp vụ
      if (managerLink) {
        managerLink.style.display = "inline-flex";
        if (!managerReviewsLink && managerLink.parentNode) {
          managerReviewsLink = document.createElement("a");
          managerReviewsLink.href = "manager-reviews.html";
          managerReviewsLink.id = "nav-manager-reviews-link";
          managerReviewsLink.className = "nav-item" + (activePageKey === "manager-reviews" ? " active" : "");
          managerReviewsLink.dataset.nav = "manager-reviews";
          managerReviewsLink.textContent = "Quản lý đánh giá";
          managerLink.insertAdjacentElement("afterend", managerReviewsLink);
        }
      }
      if (managerReviewsLink) {
        managerReviewsLink.style.display = "inline-flex";
      }
    } else {
      homeLinks.forEach((el) => { el.style.display = "inline-flex"; });
      plannerLinks.forEach((el) => { el.style.display = "inline-flex"; });
      surveyLinks.forEach((el) => { el.style.display = "inline-flex"; });
      brandLinks.forEach((el) => { el.setAttribute("href", "index.html"); });
      if (managerLink) managerLink.style.display = "none";
      if (managerReviewsLink) managerReviewsLink.style.display = "none";
    }
  } else {
    if (authLink) authLink.style.display = "inline-flex";
    if (userBadge) userBadge.style.display = "none";
    if (managerLink) managerLink.style.display = "none";
    if (managerReviewsLink) managerReviewsLink.style.display = "none";
    homeLinks.forEach((el) => { el.style.display = "inline-flex"; });
    plannerLinks.forEach((el) => { el.style.display = "inline-flex"; });
    surveyLinks.forEach((el) => { el.style.display = "inline-flex"; });
    brandLinks.forEach((el) => { el.setAttribute("href", "index.html"); });
  }
}
