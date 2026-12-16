function handlePhotoUpload(photoInputEl, photoPreviewEl){
        
    let currentPreviewURL = null;

    photoInputEl.addEventListener("change", async () => {

        const photoFile = photoInputEl.files[0];
        const photoMessageBox = photoInputEl.form.querySelector(".student-photo-message-box"); 


        photoMessageBox.textContent = "";
        photoMessageBox.classList.remove("d-block");

        // If not file uploaded return
        if (!photoFile) return;

        
        const formData = new FormData();
        formData.append("photo", photoFile);

        let data;

        try {
            const response = await fetch("/validate-photo", {
                method: "POST",
                body: formData
            });

            data = await response.json();

        } catch (error){
            console.log("Photo Validation Failed: ", error.message);
            alert("Photo upload failed. Try again.");
            return;
        }

        if (!data.ok){
            photoMessageBox.classList.add("d-block");
            photoMessageBox.textContent = data.message;
            return;
        }

        if (currentPreviewURL){
            URL.revokeObjectURL(currentPreviewURL); // Free old url from memory
        }


        photoPreviewEl.innerHTML = "";
        if (photoPreviewEl.classList.contains("avatar-upload")){
            photoPreviewEl.classList.remove("avatar-upload");
        }

        currentPreviewURL = URL.createObjectURL(photoFile);
        photoPreviewEl.style.backgroundImage = `url(${currentPreviewURL})`;

    });
}


function handleFormSubmission(form){
    form.addEventListener("submit", async (event) => {

        event.preventDefault()
        
        const submitBtn = form.querySelector('[type="submit"]');
        submitBtn.disabled = true;

        // Clear previous error messages
        let messageBoxes = form.querySelectorAll(".message-box");

        for (let box of messageBoxes){
            box.textContent = "";
            box.classList.remove("d-block");
        }


        const formData = new FormData(form);

        let data;

        try {
            const response = await fetch(form.action, {
                method: "POST",
                body: formData
            });

            data = await response.json();
        } catch(error){
            submitBtn.disabled = false;
            console.log("Submit Failed: ", error.message);
            alert("Some error occurred. Please Try again.");
            return;
        }

        if (data.ok || data.redirect){
            window.location.href = data.redirect;
            return;
        }

        submitBtn.disabled = false;
        const errorDict = data.error;

        let messageBox = form.querySelector(`.${errorDict.category}-message-box`);

        messageBox.textContent = errorDict.message;
        messageBox.classList.add("d-block")
    });

}