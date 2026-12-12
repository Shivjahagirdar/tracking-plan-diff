def track(name, props=None):
    pass

def cancel(user):
    amplitude.track("subscription_cancelled", {"reason": user.reason})
