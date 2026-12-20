document.addEventListener('DOMContentLoaded', () => {
  // Thumbnail gallery switcher on product detail page
  const mainImg = document.getElementById('mainProductImage');
  const thumbButtons = document.querySelectorAll('.tz-gallery-thumb');
  thumbButtons.forEach((btn) => {
    btn.addEventListener('click', () => {
      const src = btn.getAttribute('data-image-src');
      if (mainImg && src) {
        mainImg.src = src;
        thumbButtons.forEach((b) => b.classList.remove('border-primary'));
        btn.classList.add('border-primary');
      }
    });
  });

  // Highlight-differences toggle on compare page
  const diffToggle = document.getElementById('toggleOnlyDiffs');
  if (diffToggle) {
    diffToggle.addEventListener('change', () => {
      const rows = document.querySelectorAll('#compareTable tbody tr');
      rows.forEach((row) => {
        const isDiff = row.getAttribute('data-has-diff') === 'true';
        if (diffToggle.checked && !isDiff) {
          row.classList.add('d-none');
        } else {
          row.classList.remove('d-none');
        }
      });
    });
  }
});
