from django.shortcuts import render

def home(request):
    return render(
        request,
        "core/home.html",
        {
            "role_names": (
                request.user.groups.values_list("name", flat=True)
                if request.user.is_authenticated
                else ()
            )
        },
    )
