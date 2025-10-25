document.addEventListener("DOMContentLoaded", async () => {
  try {
    const response = await fetch("/api/summary");
    const data = await response.json();

    // ====== رسم توزيع المصاريف حسب الفئة ======
    const categories = data.by_category.map(item => item.category);
    const totals = data.by_category.map(item => item.total);

    if (categories.length > 0) {
      const ctx = document.getElementById("expenseChart").getContext("2d");
      new Chart(ctx, {
        type: "doughnut",
        data: {
          labels: categories,
          datasets: [{
            label: "المصروف حسب الفئة",
            data: totals,
            borderWidth: 1,
            backgroundColor: [
              "#ff6384", "#36a2eb", "#ffcd56", "#4bc0c0", "#9966ff", "#ff9f40"
            ]
          }]
        },
        options: {
          responsive: true,
          plugins: {
            legend: { position: "bottom" },
            title: { display: true, text: "توزيع المصاريف حسب الفئة" }
          }
        }
      });
    }

    // ====== رسم دخل مقابل مصروف ======
    const ctx2 = document.getElementById("incomeVsExpense").getContext("2d");
    new Chart(ctx2, {
      type: "bar",
      data: {
        labels: ["الدخل", "المصاريف"],
        datasets: [{
          label: "القيمة بالدولار",
          data: [data.income, data.expense],
          backgroundColor: ["#4CAF50", "#E74C3C"]
        }]
      },
      options: {
        responsive: true,
        scales: {
          y: { beginAtZero: true }
        },
        plugins: {
          legend: { display: false },
          title: { display: true, text: "دخل مقابل مصروف" }
        }
      }
    });

  } catch (error) {
    console.error("حدث خطأ أثناء جلب البيانات:", error);
  }
});
