document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("[data-demo-search]").forEach(function (input) {
    const target = document.querySelector(input.dataset.demoSearch);
    input.addEventListener("input", function () {
      const query = input.value.trim().toLowerCase();
      target.querySelectorAll("tbody tr").forEach(function (row) {
        row.hidden = query ? !row.textContent.toLowerCase().includes(query) : false;
      });
    });
  });
});
