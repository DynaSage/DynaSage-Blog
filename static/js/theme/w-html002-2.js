
   var slideIndex = 0;
   var slides, dots, autoTimeout;
   var lastIndex = 0;
   var touchStartX = 0;
   var touchEndX = 0;

   function showSlides(auto = true, direction = 1) {
       slides = document.getElementsByClassName("mySlides");
       dots = document.getElementsByClassName("dot");
       for (let i = 0; i < slides.length; i++) {
           slides[i].classList.remove("active", "fade-left", "fade-right");
           slides[i].style.display = "none";
       }
       for (let i = 0; i < dots.length; i++) {
           dots[i].className = dots[i].className.replace(" activa", "");
       }

       if (auto) {
           lastIndex = slideIndex;
           slideIndex++;
           if (slideIndex > slides.length) slideIndex = 1;
           direction = (slideIndex > lastIndex || (slideIndex === 1 && lastIndex === slides.length)) ? 1 : -1;
       }

       let prev = lastIndex - 1;
       let curr = slideIndex - 1;

       if (prev >= 0 && prev < slides.length && prev !== curr) {
           slides[prev].style.display = "block";
           slides[prev].classList.add(direction === 1 ? "fade-left" : "fade-right");
           setTimeout(() => {
               if (slides[prev].classList.contains("active")) return; // shown again meanwhile
               slides[prev].style.display = "none";
               slides[prev].classList.remove("fade-left", "fade-right");
           }, 700);
       }

       slides[curr].style.display = "block";
       slides[curr].classList.add("active");
       dots[curr].className += " activa";

       if (autoTimeout) clearTimeout(autoTimeout);
       autoTimeout = setTimeout(() => showSlides(true), 5000);
   }

   function plusSlides(position) {
       lastIndex = slideIndex;
       slideIndex += position;
       if (slideIndex > slides.length) slideIndex = 1;
       else if (slideIndex < 1) slideIndex = slides.length;
       showSlides(false, position);
   }

   function currentSlide(index) {
       lastIndex = slideIndex;
       slideIndex = index;
       let direction = (slideIndex > lastIndex) ? 1 : -1;
       showSlides(false, direction);
   }

   function handleTouchStart(e) {
       touchStartX = e.touches[0].clientX;
   }

   function handleTouchMove(e) {
       touchEndX = e.touches[0].clientX;
   }

   function handleTouchEnd() {
       const swipeThreshold = 50; // Minimum distance for a swipe
       const swipeDistance = touchEndX - touchStartX;

       if (Math.abs(swipeDistance) > swipeThreshold) {
           if (swipeDistance > 0) {
               // Swipe right, go to previous slide
               plusSlides(-1);
           } else {
               // Swipe left, go to next slide
               plusSlides(1);
           }
       }
       touchStartX = 0;
       touchEndX = 0;
   }

   window.onload = function() {
       slides = document.getElementsByClassName("mySlides");
       for (let i = 0; i < slides.length; i++) {
           slides[i].style.position = "absolute";
           slides[i].style.width = "100%";
           slides[i].style.top = "0";
           slides[i].style.left = "0";
       }
       const carousel = document.querySelector(".ss-container");
       carousel.addEventListener("touchstart", handleTouchStart, false);
       carousel.addEventListener("touchmove", handleTouchMove, false);
       carousel.addEventListener("touchend", handleTouchEnd, false);
       showSlides(true);
   };
