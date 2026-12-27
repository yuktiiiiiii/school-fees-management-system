(function () {
    "use strict";

    window.FMSAuth = {
        getToken() {
            return "";
        },

        getRole() {
            return localStorage.getItem("fms_role") || "admin";
        },

        getUsername() {
            return localStorage.getItem("fms_username") || "Demo Admin";
        },

        logout() {
            localStorage.removeItem("fms_role");
            localStorage.removeItem("fms_username");
            localStorage.removeItem("fms_logged_in");
            window.location.replace("/");
        },

        requireAuth() {
            return true;
        },

        redirectByRole() {},

        async fetch(url, options = {}) {
            const headers = new Headers(options.headers || {});

            headers.delete("Authorization");
            headers.set("X-Demo-Role", this.getRole());
            headers.set("X-Demo-Username", this.getUsername());

            if (options.body && !headers.has("Content-Type")) {
                headers.set("Content-Type", "application/json");
            }

            return fetch(url, {
                ...options,
                headers
            });
        }
    };
})();