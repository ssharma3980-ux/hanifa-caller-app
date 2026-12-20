#include <cstdint>
#include <cstddef>
// Result slots: outstanding rupees, awaiting review, approved, paid, overdue rupees.
extern "C" void summarize(const int64_t* rows, size_t count, int64_t* result) {
    for (size_t i=0; i<count; ++i) {
        const auto amount=rows[3*i], status=rows[3*i+1], late=rows[3*i+2];
        if (status==4) { ++result[3]; continue; }
        result[0]+=amount;
        if(status==1 || status==2) ++result[status];
        if(late && status==2) result[4]+=amount;
    }
}
